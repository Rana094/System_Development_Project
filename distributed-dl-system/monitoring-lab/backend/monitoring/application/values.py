"""Small explicit availability values:absence is never a measured zero."""
import math
import re


def numeric(value,*,integer=False,maximum=2**53-1):
    return type(value) in ((int,) if integer else (int,float)) and 0<=value<=maximum and (type(value) is int or math.isfinite(value))


def metric(value=None,unit='count',status='NOT_INSTRUMENTED',reason=None):
    return dict(value=value,unit=unit,status=status if value is None else 'AVAILABLE',reason=reason)


def measured(value,unit,*,integer=False):
    return metric(value if numeric(value,integer=integer) else None,unit,'UNAVAILABLE' if value is None else 'INVALID_RECORD')


def text(value,limit=256):
    return value if isinstance(value,str) and 0<len(value)<=limit and not any(ord(c)<32 for c in value) else None


def digest(value):return isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value) is not None
