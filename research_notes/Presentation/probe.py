"""What Blender 5's sequencer, mixdown, sound reading, text drawing and film writing really do. The note beside this file quotes its output.
Run it with any Blender 5:  python probe.py [folder]   or   blender -b -P probe.py -- [folder]"""
import os, sys, tempfile, wave
import numpy as np
import bpy, aud, blf

d = ([a for a in sys.argv[sys.argv.index('--') + 1:]] if '--' in sys.argv else sys.argv[1:]) or [tempfile.mkdtemp()]
d = os.path.abspath(d[0]); os.makedirs(d, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; r = sc.render; r.fps = 24


def png(path, rgb, w=64, h=36):
    im = bpy.data.images.new('x', w, h, alpha=True); a = np.empty((h, w, 4), np.float32); a[:] = (*rgb, 1)
    im.pixels.foreach_set(a.ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)


def px(path):
    im = bpy.data.images.load(path); im.colorspace_settings.name = 'Non-Color'; w, h = im.size
    a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    return np.round(a.reshape(h, w, 4)[::-1] * 255).astype(int)


def tone(path, seconds, rate=48000):
    t = np.arange(int(seconds * rate)) / rate
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes((np.cos(2 * np.pi * 440 * t) * 16000).astype('<i2').tobytes())


print('Blender', bpy.app.version_string)
for k in range(6): png(f'{d}/a{k}.png', (.5, .25, .75)); png(f'{d}/b{k}.png', (.1, .6, .2))
ed = sc.sequence_editor_create()
strips = []
for name, channel, start in (('a', 1, 1), ('b', 2, 5)):
    s = ed.strips.new_image(name, f'{d}/{name}0.png', channel, start)
    for k in range(1, 6): s.elements.append(f'{name}{k}.png')
    strips.append(s)
ed.strips.new_effect('cross', 'CROSS', 3, 5, length=2, input1=strips[0], input2=strips[1])
print('strip methods:', [f.identifier for f in ed.strips.bl_rna.functions])
print('sequencer_scene on the context:', bpy.context.sequencer_scene)
r.resolution_x, r.resolution_y = 64, 36; sc.frame_start, sc.frame_end = 1, 10; r.image_settings.file_format = 'PNG'
for view in ('AgX', 'Standard'):
    sc.view_settings.view_transform = view
    out = []
    for f in (1, 5, 6, 8):
        sc.frame_set(f); r.filepath = f'{d}/out_{view}_{f}.png'; bpy.ops.render.render(write_still=True); out.append(px(r.filepath)[18, 32, :3].tolist())
    print(f'{view}: frames 1, 5, 6, 8 through the sequencer', out, ' stored', px(f'{d}/a0.png')[0, 0, :3].tolist(), px(f'{d}/b0.png')[0, 0, :3].tolist())

x = ed.strips[0]; ed.strips.remove(x); print('after removing one input of the cross, strips left:', [t.name for t in ed.strips])
def fresh():
    sc.sequence_editor_clear(); return sc.sequence_editor_create()
tone(f'{d}/t.wav', 1); ed = fresh()
s = ed.strips.new_sound('t', f'{d}/t.wav', 1, 3)
s.frame_start = 3.5; print('a strip set to start at frame 3.5 starts at', s.frame_start)
for start, end in ((2, 12), (3, 12), (25, 48)):
    ed = fresh()
    ed.strips.new_sound('t', f'{d}/t.wav', 1, start); sc.frame_end = end
    bpy.ops.sound.mixdown(filepath=f'{d}/mix.wav', container='WAV', codec='PCM', format='S16')
    with wave.open(f'{d}/mix.wav') as w: n = w.getnframes(); x = np.frombuffer(w.readframes(n), '<i2').reshape(-1, w.getnchannels())
    print(f'mixdown, strip at frame {start}, {end} frames: first loud sample {np.nonzero(np.abs(x[:, 0]) > 1000)[0][0]} (exact: {(start - 1) * 2000}), length {n} (picture: {end * 2000})')
tone(f'{d}/u.wav', .5, 44100)
for name in ('t.wav', 'u.wav'):
    a = aud.Sound(f'{d}/{name}'); print('aud', name, 'specs', a.specs, 'samples', a.data().shape, 'resampled to 48000:', a.resample(48000, 1).data().shape)

for words in ('Hello', 'Ж Ω é', '漢字', '한글', 'हिन्दी', 'مرحبا', 'שלום'):
    blf.size(0, 64); print('blf', repr(words), 'whole', blf.dimensions(0, words)[0], 'sum of letters', sum(blf.dimensions(0, c)[0] for c in words))

ed = fresh()
ed.strips.new_sound('t', f'{d}/t.wav', 1, 1); s = ed.strips.new_image('a', f'{d}/a0.png', 2, 1)
for k in range(1, 6): s.elements.append(f'a{k}.png')
sc.frame_end = 6; r.image_settings.media_type = 'VIDEO'; r.ffmpeg.format = 'MPEG4'; r.ffmpeg.codec = 'H264'; r.ffmpeg.audio_codec = 'AAC'; r.filepath = f'{d}/own.mp4'
bpy.ops.render.render(animation=True)
print("Blender's own FFmpeg wrote MP4 with sound:", os.path.isfile(f'{d}/own.mp4') and os.path.getsize(f'{d}/own.mp4') > 500)
