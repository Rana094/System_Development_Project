export const pages = [
  { path: '/', title: 'Overview', icon: '◈', section: 'Workspace', description: 'A future summary of cluster resources and training activity.' },
  { path: '/nodes', title: 'Worker nodes', icon: '▦', section: 'Workspace', description: 'Future resource observations for pi01, pi02 and pi03.' },
  { path: '/jobs', title: 'Training jobs', icon: '▷', section: 'Workspace', description: 'Future owner-scoped job status, attempts and training progress.' },
  { path: '/scheduler', title: 'Scheduler', icon: '⇄', section: 'Workspace', description: 'Future read-only queue and placement observations.' },
  { path: '/checkpoints', title: 'Checkpoints', icon: '▣', section: 'Workspace', description: 'Future checkpoint metadata and committed training steps.' },
  { path: '/recovery', title: 'Fault recovery', icon: '↻', section: 'Workspace', description: 'Recovery, connectivity and clearly simulated monitoring-local actions.' },
  { path: '/cache', title: 'Cache registry', icon: '▤', section: 'Infrastructure', description: 'Future verified cache inventory and dataset coverage observations.' },
  { path: '/nfs', title: 'NFS storage', icon: '⌁', section: 'Infrastructure', description: 'Future mount observations, freshness and separate I/O status.' },
  { path: '/power', title: 'ESP32 recovery', icon: 'ϟ', section: 'Infrastructure', description: 'Simulated power cards with separate connectivity, agent and ESP32 evidence.' },
  { path: '/settings', title: 'Settings', icon: '⚙', section: 'Infrastructure', description: 'Future monitoring configuration and source information.' },
  { path: '/experiments', title: 'Experiments', icon: '⚗', section: 'Workspace', description: 'Experiment records and controlled comparisons.' },
  { path: '/reports', title: 'Reports', icon: '▧', section: 'Workspace', description: 'Provenance-aware summaries and CSV/JSON exports.' },
  { path: '/live', title: 'Live monitoring', icon: '◉', section: 'Infrastructure', description: 'Read-only node and NFS metrics from configured sources.' },
  { path: '/alerts', title: 'Alerts & notifications', icon: '♧', section: 'Infrastructure', description: 'Thresholds, active alerts, acknowledgment and monitoring-local history.' },
] as const;

export type Page = typeof pages[number];
