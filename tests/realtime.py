"""Exercise the actual VST3 in real-time mode. Usage: python tests/realtime.py binary speech.wav"""
import ctypes as c
import sys
import time
import uuid

import numpy as np
import soundfile as sf

P, I, U, F = c.c_void_p, c.c_int32, c.c_uint64, c.c_float


class Setup(c.Structure):
    _fields_ = [('mode', I), ('format', I), ('block', I), ('rate', c.c_double)]


class Bus(c.Structure):
    _fields_ = [('channels', I), ('silence', U), ('samples', c.POINTER(P))]


class Process(c.Structure):
    _fields_ = [('mode', I), ('format', I), ('frames', I), ('n_in', I), ('n_out', I),
                ('inputs', c.POINTER(Bus)), ('outputs', c.POINTER(Bus)), ('optional', P * 5)]


def iid(s):
    uid = uuid.UUID(s)
    return uid.bytes_le if sys.platform == 'win32' else uid.bytes


def method(obj, slot, *args):
    vtable = c.cast(obj, c.POINTER(c.POINTER(P)))[0]
    return c.CFUNCTYPE(I, P, *args)(vtable[slot])


def check(code):
    if code != 0:
        raise RuntimeError(f'VST3 error {code}')


def render(factory, rate, block, audio):
    # IPluginFactory -> IComponent -> IAudioProcessor. Query the actual exported class ID.
    info = c.create_string_buffer(116)
    check(method(factory, 5, I, P)(factory, 0, info))
    comp, proc = P(), P()
    check(method(factory, 6, P, P, P)(factory, info, iid('E831FF31-F2D5-4301-928E-BBEE25697802'), c.byref(comp)))
    check(method(comp, 3, P)(comp, None))
    check(method(comp, 0, P, P)(comp, iid('42043F99-B7DA-453C-A569-E79D9AAEC33D'), c.byref(proc)))
    ch = len(audio)
    layout = U(3 if ch == 2 else 1 << 19)
    check(method(proc, 3, P, I, P, I)(proc, c.byref(layout), 1, c.byref(layout), 1))
    check(method(proc, 7, P)(proc, c.byref(Setup(0, 0, block, rate))))
    check(method(comp, 11, c.c_uint8)(comp, 1))
    latency = method(proc, 6)(proc)
    check(method(proc, 8, c.c_uint8)(proc, 1))
    samples = np.pad(audio, ((0, 0), (0, latency + block)))
    result = np.zeros_like(samples)
    src, dst = (P * ch)(), (P * ch)()
    data = Process(0, 0, block, 1, 1, c.pointer(Bus(ch, 0, src)), c.pointer(Bus(ch, 0, dst)))
    process = method(proc, 9, P)
    arg = c.byref(data)
    times = []
    start = time.perf_counter()
    for pos in range(0, samples.shape[1] - block + 1, block):
        for channel in range(ch):
            src[channel] = samples[channel].ctypes.data + pos * 4
            dst[channel] = result[channel].ctypes.data + pos * 4
        data.outputs[0].silence = 0
        wait = start + pos / rate - time.perf_counter()
        if wait > 0:
            time.sleep(wait)
        stamp = time.perf_counter()
        code = process(proc, arg)
        times.append((time.perf_counter() - stamp) * 1000)
        check(code)
    check(method(proc, 8, c.c_uint8)(proc, 0))
    check(method(comp, 11, c.c_uint8)(comp, 0))
    check(method(comp, 4)(comp))
    method(proc, 2)(proc)
    method(comp, 2)(comp)
    return result[:, latency:latency + audio.shape[1]], latency, np.array(times)


def run(factory, rate, block, channels, voice, voice_rate):
    rng = np.random.default_rng(42)
    ref = np.zeros(rate * 6, dtype=np.float32)
    ref[rate:rate * 5] = np.interp(np.arange(rate * 4) * voice_rate / rate,
                                   np.arange(len(voice)), voice, right=0)
    ref *= 0.6 / np.max(np.abs(ref))
    noise = rng.normal(0, 0.025, (channels, len(ref))).astype(np.float32)
    audio = ref + noise
    out, latency, times = render(factory, rate, block, audio)
    assert np.isfinite(out).all()
    pause = slice(-rate // 2, None)
    reduction = 20 * np.log10(noise[:, pause].std() / max(out[:, pause].std(), 1e-10))
    corr = min(np.corrcoef(ref, y)[0, 1] for y in out)
    budget = 1000 * block / rate
    p99 = np.percentile(times, 99)
    print(f'{rate}Hz {channels}ch {block} frames | latency={latency} | '
          f'noise drop={reduction:.1f}dB speech corr={corr:.3f} | '
          f'budget={budget:.2f}ms avg={times.mean():.2f}ms p99={p99:.2f}ms '
          f'max={times.max():.2f}ms over={sum(times > budget)}/{len(times)}', flush=True)
    expected_latency = 2400 if rate == 48000 else 2719
    return (reduction > 6 and corr > 0.55 and latency == expected_latency
            and (block < 512 or p99 < budget))


if __name__ == '__main__':
    lib = c.CDLL(sys.argv[1])
    lib.GetPluginFactory.restype = P
    factory = lib.GetPluginFactory()
    voice, voice_rate = sf.read(sys.argv[2], dtype='float32', always_2d=True)
    results = []
    for config in [(48000, 512, 2), (48000, 1024, 2), (44100, 512, 2),
                   (48000, 256, 2), (48000, 128, 2), (48000, 512, 1)]:
        results.append(run(factory, *config, voice[:, 0], voice_rate))
    method(factory, 2)(factory)
    if not all(results):
        sys.exit('Failed speech, latency, suppression or timing check')
