"""Read-only Linux sampler and pure parsers. Standard library; no NFS payload access."""
import hashlib
import math
import os
from pathlib import Path
import re
import time
import uuid

LIMIT=2*1024*1024
COUNTERS=('read_payload_bytes_total','write_payload_bytes_total','rpc_operations_total','rpc_transmissions_total','rpc_rtt_microseconds_total','rpc_rtt_observations_total')
LOCAL_FS={'ext2','ext3','ext4','xfs','btrfs','tmpfs','overlay','f2fs','zfs','ramfs'}


def uint(value):
    if not re.fullmatch(r'\d{1,20}',str(value)) or not 0<=int(value)<2**64:raise ValueError('Invalid counter')
    return int(value)


def unescape(value):
    return re.sub(r'\\(040|011|012|134)',lambda m:chr(int(m[1],8)),value)


def mount_info(text):
    rows=[]
    for line in text.splitlines():
        if len(rows)>=256:raise ValueError('Mount catalog limit')
        try:
            head,tail=line.split(' - ',1);left=head.split();right=tail.split()
            if len(left)<6 or len(right)<3:raise ValueError('Malformed mountinfo')
            rows.append(dict(id=str(uint(left[0])),root=unescape(left[3]),mount_point=unescape(left[4]),
                             access='ro' if 'ro' in left[5].split(',') else 'rw',filesystem=right[0],device=unescape(right[1])))
        except (ValueError,IndexError):raise ValueError('Malformed mountinfo') from None
    return rows


def mount_stats(text):
    """Mountstats1.0/1.1; bytes[4:6] are server READ/WRITE payload, not syscalls/NIC."""
    result={};current=None;in_ops=False
    for line in text.splitlines():
        line=line.strip()
        if line.startswith('device '):
            current=None;in_ops=False
            match=re.fullmatch(r'device (\S+) mounted on (\S+) with fstype (nfs4?) statvers=(\S+)',line)
            if not match:continue
            device,mount,fs,version=match.groups();key=(unescape(device),unescape(mount),fs)
            if key in result:raise ValueError('Ambiguous duplicate mountstats identity')
            current=dict(version=version,age=None,counters={name:None for name in COUNTERS},ops={},flags=[])
            result[key]=current
            if version not in ('1.0','1.1'):current['flags'].append('unsupported_mountstats_version')
            continue
        if current is None or current['version'] not in ('1.0','1.1'):continue
        try:
            if line.startswith('age:'):current['age']=uint(line.split()[1])
            elif line.startswith('bytes:'):
                values=[uint(v) for v in line.split()[1:]]
                if len(values)!=8:raise ValueError('Unsupported bytes layout')
                current['counters']['read_payload_bytes_total']=values[4];current['counters']['write_payload_bytes_total']=values[5]
            elif line.startswith('RPC iostats version:'):
                words=line.split();current['rpc_version']=words[3]
            elif line=='per-op statistics':in_ops=True
            elif in_ops and line:
                name,raw=line.split(':',1)
                if not re.fullmatch(r'[A-Z0-9_]+',name) or name in current['ops']:raise ValueError('Invalid RPC operation')
                values=[uint(v) for v in raw.split()]
                if len(values) not in (8,9) or values[1]<values[0]:raise ValueError('Invalid RPC fields')
                current['ops'][name]=values
        except (ValueError,IndexError):current['flags'].append('malformed_mountstats')
    for current in result.values():
        ops=current['ops']
        if current.get('rpc_version') in ('1.0','1.1') and ops and 'malformed_mountstats' not in current['flags']:
            counters=current['counters']
            for name,index,factor in (('rpc_operations_total',0,1),('rpc_transmissions_total',1,1),('rpc_rtt_microseconds_total',6,1000),('rpc_rtt_observations_total',0,1)):
                try:counters[name]=uint(sum(row[index]*factor for row in ops.values()))
                except ValueError:current['flags'].append('counter_overflow');counters[name]=None
        else:current['flags'].append('rpc_metrics_unavailable')
        if 'malformed_mountstats' in current['flags']:current['counters']={name:None for name in COUNTERS}
        current['cohort']=hashlib.sha256(','.join(sorted(ops)).encode()).hexdigest()[:12]
    return result


def cpu_ticks(text):
    rows={}
    for line in text.splitlines():
        values=line.split()
        if not values or not re.fullmatch(r'cpu\d*',values[0]):continue
        if len(values)<5 or len(rows)>=1025:raise ValueError('Unsupported CPU counters')
        # guest/guest_nice are already contained in user/nice: exclude columns8/9.
        ticks=[uint(v) for v in values[1:9]]
        ticks+= [0]*(8-len(ticks));rows[values[0]]=ticks
    if 'cpu' not in rows:raise ValueError('Aggregate CPU missing')
    return rows


def cpu_percent(old,new):
    if old is None or len(old)!=len(new) or any(b<a for a,b in zip(old,new)):return None
    delta=[b-a for a,b in zip(old,new)];total=sum(delta)
    return 100*(total-delta[3]-delta[4])/total if total>0 else None


def memory(text):
    values={}
    for line in text.splitlines():
        words=line.split()
        if len(words)==3 and words[2]=='kB':values[words[0].rstrip(':')]=uint(words[1])*1024
    def item(name):return values.get(name)
    total,available=item('MemTotal'),item('MemAvailable');swap,free=item('SwapTotal'),item('SwapFree')
    used=total-available if total is not None and available is not None and 0<=available<=total else None
    swapped=swap-free if swap is not None and free is not None and 0<=free<=swap else None
    return dict(total_bytes=total,available_bytes=available,used_bytes=used,usage_percent=used/total*100 if used is not None and total else None,
                swap_total_bytes=swap,swap_used_bytes=swapped,swap_usage_percent=swapped/swap*100 if swapped is not None and swap else None)


def network(text):
    result={}
    for line in text.splitlines():
        if ':' not in line:continue
        name,raw=line.split(':',1);values=raw.split();name=name.strip()
        if not re.fullmatch(r'[A-Za-z0-9_.:-]{1,40}',name) or len(values)!=16 or len(result)>=64:raise ValueError('Invalid network counters')
        result[name]=(uint(values[0]),uint(values[8]))
    return result


def rate(previous,current,elapsed):
    if previous is None or not 0<elapsed<=120 or current<previous:return None
    value=(current-previous)*8/elapsed
    return value if math.isfinite(value) else None


def read_text(path):
    with open(path,'rb') as stream:data=stream.read(LIMIT+1)
    if len(data)>LIMIT:raise ValueError('Kernel interface exceeds bound')
    return data.decode('utf-8',errors='strict')


class LinuxSampler:
    def __init__(self,node_id,reader=read_text,statvfs=os.statvfs,clock=time.time,monotonic=time.monotonic,namespace=None):
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}',node_id):raise ValueError('Invalid node identity')
        self.node_id=node_id;self.reader=reader;self.statvfs=statvfs;self.clock=clock;self.monotonic=monotonic
        self.namespace=namespace or (lambda:os.readlink('/proc/self/ns/mnt'))
        self.instance=uuid.uuid4().hex;self.previous=None;self.mount_epochs={}
    def sample(self):
        at=self.clock();mono=self.monotonic();errors={}
        def read(path,parser):
            try:return parser(self.reader(path))
            except (OSError,ValueError,UnicodeError,IndexError,OverflowError):errors[path]='unavailable_or_unsupported';return None
        boot=read('/proc/sys/kernel/random/boot_id',lambda t:t.strip());epoch=self.instance+':'+(boot or 'unknown')
        old=self.previous if self.previous and self.previous['epoch']==epoch else None
        elapsed=mono-old['mono'] if old else 0
        cpu=read('/proc/stat',cpu_ticks);mem=read('/proc/meminfo',memory)
        def uptime(t):
            value=float(t.split()[0])
            if not math.isfinite(value) or value<0:raise ValueError
            return value
        up=read('/proc/uptime',uptime);nics=read('/proc/net/dev',network)
        mounts=read('/proc/self/mountinfo',mount_info);stats=read('/proc/self/mountstats',mount_stats)
        try:namespace=self.namespace()
        except OSError:namespace='unknown';errors['mount_namespace']='unavailable'
        thermal=None
        # Discover only thermal sysfs metadata, never invoke vcgencmd or a command.
        for index in range(16):
            try:
                root=f'/sys/class/thermal/thermal_zone{index}'
                kind=self.reader(root+'/type').strip().lower()
                if kind not in ('cpu-thermal','cpu_thermal','bcm2835_thermal','x86_pkg_temp','soc-thermal'):continue
                value=float(self.reader(root+'/temp').strip())/1000
                if math.isfinite(value) and -40<=value<=150:thermal=value;break
            except (OSError,ValueError,UnicodeError):continue
        if thermal is None:errors['cpu_temperature']='unavailable'
        disk=None
        if mounts is not None and any(row['mount_point']=='/' and row['filesystem'] in LOCAL_FS for row in mounts):
            try:
                fs=self.statvfs('/');total=fs.f_blocks*fs.f_frsize;free=fs.f_bfree*fs.f_frsize;available=fs.f_bavail*fs.f_frsize
                disk=dict(mount_point='/',total_bytes=total,free_bytes=free,available_bytes=available,used_bytes=total-free,usage_percent=(total-free)/total*100 if total else None)
            except OSError:errors['local_root_disk']='unavailable'
        else:errors['local_root_disk']='not_confirmed_local_skip_statvfs'
        net=[]
        for name,(rx,tx) in (nics or {}).items():
            baseline=(old['network'] or {}).get(name) if old else None
            net.append(dict(interface=name,rx_bytes_total=str(rx),tx_bytes_total=str(tx),
                            rx_bits_per_second=rate(baseline[0] if baseline else None,rx,elapsed),tx_bits_per_second=rate(baseline[1] if baseline else None,tx,elapsed)))
        nfs=[];present=set()
        for mount in mounts or []:
            if mount['filesystem'] not in ('nfs','nfs4'):continue
            row=(stats or {}).get((mount['device'],mount['mount_point'],mount['filesystem']))
            identity=f"{self.node_id}:{namespace}:{mount['id']}";present.add(identity)
            old_age,generation=self.mount_epochs.get(identity,(None,0));age=row['age'] if row else None
            if old_age is not None and age is not None and age<old_age:generation+=1
            self.mount_epochs[identity]=(age,generation)
            server,sep,export=mount['device'].rpartition(':/')
            if not sep:server=mount['device'];export='unknown'
            counters=row['counters'] if row else {name:None for name in COUNTERS}
            digest=hashlib.sha256(f"{epoch}:{identity}:{mount['root']}:{mount['device']}:{generation}:{row['cohort'] if row else 'unknown'}".encode()).hexdigest()
            nfs.append(dict(schema_version=1,mount=dict(mount_id=identity,worker_id=self.node_id,server_id=server,export='/'+export,
                            mount_point=mount['mount_point'],namespace_id=namespace,access=mount['access'],filesystem=mount['filesystem']),
                            observed_at=at,monotonic_seconds=mono,counter_epoch=digest,state='mounted',role='client',origin='actual',source_id='sidecar:'+self.node_id,
                            counters={name:None if value is None else str(value) for name,value in counters.items()},
                            quality_flags=(row['flags'] if row else ['mountstats_unavailable']),io_health='not_probed'))
        self.mount_epochs={key:value for key,value in self.mount_epochs.items() if key in present}
        self.previous=dict(epoch=epoch,mono=mono,cpu=cpu,network=nics)
        return dict(schema_version=1,node_id=self.node_id,origin='actual',source_id='sidecar:'+self.node_id,instance_id=self.instance,
                    observed_at=at,monotonic_seconds=mono,boot_id=boot,heartbeat=dict(sampled_at=at,status='degraded' if errors else 'ok'),
                    cpu=dict(usage_percent=cpu_percent((old['cpu'] or {}).get('cpu') if old else None,cpu['cpu']) if cpu else None,
                             per_core=[dict(core=name,usage_percent=cpu_percent((old['cpu'] or {}).get(name) if old else None,ticks)) for name,ticks in (cpu or {}).items() if name!='cpu'],
                             logical_cores=len(cpu)-1 if cpu else None,window_seconds=elapsed if elapsed>0 else None),
                    memory=mem,temperature_c=thermal,uptime_seconds=up,disk=disk,network=net,nfs=nfs,
                    nfs_catalog_status='available' if mounts is not None else 'unavailable',component_errors=errors)
