"""Benchmark a fixed synthetic block in memory. Do not make audio or device calls."""
import json
import platform
import time
import tracemalloc

import numpy as np

from michub.noise_filter import suppress_clicks


def rms(samples):
    return float(np.sqrt(np.mean(samples**2)))


def db_ratio(a,b):
    return 20*np.log10(max(rms(a),1e-12)/max(rms(b),1e-12))


def measure(operation, block, count=6000):
    for _ in range(200):
        operation(block)
    durations=np.empty(count)
    cpu_start=time.process_time_ns()
    wall_start=time.perf_counter_ns()
    for index in range(count):
        start=time.perf_counter_ns()
        operation(block)
        durations[index]=(time.perf_counter_ns()-start)/1000
    cpu=time.process_time_ns()-cpu_start
    wall=time.perf_counter_ns()-wall_start
    tracemalloc.start()
    for _ in range(120):
        operation(block)
    current, peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"blocks":count, "median_us":float(np.median(durations)),
            "p95_us":float(np.percentile(durations,95)),
            "p99_us":float(np.percentile(durations,99)), "max_us":float(np.max(durations)),
            "wall_s":wall/1e9, "process_cpu_s":cpu/1e9,
            "equivalent_one_core_percent_at_50_blocks_per_s":cpu/count/1e9*50*100,
            "tracemalloc_peak_bytes":peak, "tracemalloc_final_bytes":current}


def bypass(block):
    return block


t=np.arange(960)/48000
clean=(.15*np.sin(2*np.pi*190*t)+.05*np.sin(2*np.pi*570*t)).astype(np.float32)
rng=np.random.default_rng(34)
noise=rng.normal(0, .30, size=48).astype(np.float32)
click=clean.copy()
click[480:528]+=noise
impulse=clean.copy()
impulse[500]+=.78
voice_data={}
for name, block, window in (("one_ms_broadband",click,slice(480,528)),
                            ("single_sample",impulse,slice(498,504))):
    result=suppress_clicks(block)
    voice_data[name]={
        "residual_change_db":float(db_ratio((result-clean)[window],(block-clean)[window])),
        "untouched_region_max_abs_error":float(np.max(np.abs(result[:400]-clean[:400]))),
        "samples_in":len(block),"samples_out":len(result),
        "output_dtype":str(result.dtype),
    }
fricative=clean.copy()
fricative[384:576]+=rng.normal(0,.12,size=192).astype(np.float32)
window=slice(384,576)
voice_data["synthetic_fricative_warning_db"]=float(db_ratio(
    (suppress_clicks(fricative)-clean)[window],(fricative-clean)[window]))
print(json.dumps({
    "python":platform.python_version(),"numpy":np.__version__,"machine":platform.machine(),
    "sample_rate":48000,"block_samples":960,"lookahead_blocks":0,
    "signal_cases":voice_data,
    "bypass_call_overhead":measure(bypass,click),
    "enabled_clean":measure(suppress_clicks,clean),
    "enabled_with_click":measure(suppress_clicks,click),
},indent=2))
