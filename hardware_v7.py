"""Local telemetry; missing sensors remain unknown, never invented."""
import psutil
from pc_awareness import temperatures
_nvml=None
def sample(cfg):
    global _nvml
    d={'cpu_usage':round(psutil.cpu_percent(None),1),
       'ram_usage':round(psutil.virtual_memory().percent,1),
       'ram_used_gb':round(psutil.virtual_memory().used/1024**3,1),
       'cpu_frequency_mhz':round(psutil.cpu_freq().current) if psutil.cpu_freq() else None}
    try:
        if _nvml is None:
            import pynvml
            pynvml.nvmlInit()
            _nvml=(pynvml,pynvml.nvmlDeviceGetHandleByIndex(0))
        nv,h=_nvml
        d['gpu_usage']=int(nv.nvmlDeviceGetUtilizationRates(h).gpu)
        d['gpu_temp']=int(nv.nvmlDeviceGetTemperature(h,nv.NVML_TEMPERATURE_GPU))
        mem=nv.nvmlDeviceGetMemoryInfo(h)
        d['gpu_vram_used_gb']=round(mem.used/1024**3,2)
        d['gpu_vram_total_gb']=round(mem.total/1024**3,2)
    except Exception:pass
    # LibreHardwareMonitor is optional and must be explicitly enabled
    for k,v in temperatures(cfg).items():d[k+'_temp']=v
    return d
def exceeded(d,cfg):
    for metric,key in [('cpu_usage','cpu_usage_warning_percent'),('ram_usage','ram_usage_warning_percent'),
                       ('gpu_usage','gpu_usage_warning_percent'),('cpu_temp','cpu_temp_warning_c'),
                       ('gpu_temp','gpu_temp_warning_c')]:
        if metric in d and d[metric] is not None and d[metric]>=cfg.get(key,9999):return metric
    return None
