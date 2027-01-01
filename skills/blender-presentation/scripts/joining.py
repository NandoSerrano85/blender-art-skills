"""PNG frames -> one film: a looping .webp or .gif (Pillow), or an .mp4, with a sound if one is given. An MP4 is written by the ffmpeg
program when there is one, and otherwise by the FFmpeg inside Blender.

    import joining
    joining.join(paths, 'out/loop.webp', fps=24)
    joining.join(paths, 'out/film.mp4', fps=24, sound='out/film.wav')     # WebP and GIF hold no sound

motion.join and show.write use it."""
import math, os, shutil, subprocess, tempfile
import bpy
if bpy.app.version < (5, 0): raise RuntimeError(f'joining.py needs Blender 5.0 or later; this is {bpy.app.version_string}. Blender 4 is not supported.')


def join(paths, dst, fps, scale=1.0, sound=None):
    """The frames in the order given, each shown for 1 / fps seconds. Returns dst. sound: a sound file for an .mp4, cut where the picture ends."""
    paths = [str(p) for p in paths]; low = dst.lower()
    if sound and not low.endswith('.mp4'): raise ValueError(f'join: {os.path.basename(dst)} holds no sound, an .mp4 does')
    if low.endswith('.mp4'):
        with tempfile.TemporaryDirectory() as d:            # numbered copies: whatever the frames are called, in the order given, and no left-over of a longer run
            for i, p in enumerate(paths): shutil.copyfile(p, os.path.join(d, f'{i:05d}.png'))
            if shutil.which('ffmpeg'): _program(d, dst, fps, scale, sound)
            else: _blender(d, len(paths), dst, fps, scale, sound)
        return dst
    try: from PIL import Image
    except ImportError: raise ValueError(f'join: a {os.path.splitext(dst)[1]} needs Pillow. Write .mp4, or pip install pillow') from None
    ims = [Image.open(p) for p in paths]
    if scale != 1: ims = [i.resize((round(i.width * scale), round(i.height * scale)), Image.LANCZOS) for i in ims]
    unit, every = (1, 1) if dst.endswith('.webp') else (10, max(1, math.ceil(fps / 50 - 1e-6)))       # a GIF counts in hundredths of a second, and viewers slow down what is shown for less than two
    ends = [round(1000 * k / fps / unit) * unit for k in [*range(0, len(ims), every), len(ims)]]; ims = ims[::every]; last = [b - a for a, b in zip(ends, ends[1:])]        # rounded where each ends, so that the whole is as long as it should be
    if dst.endswith('.webp'): ims[0].save(dst, save_all=True, append_images=ims[1:], duration=last, loop=0, quality=88, method=4)
    else:
        q = [i.convert('RGB').quantize(255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for i in ims]
        q[0].save(dst, save_all=True, append_images=q[1:], duration=last, loop=0)
    return dst


def _program(d, dst, fps, scale, sound):
    size = [] if scale == 1 else [f'scale=iw*{scale}:ih*{scale}:flags=lanczos']
    more = ['-i', sound, '-c:a', 'aac', '-shortest'] if sound else []
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-i', os.path.join(d, '%05d.png'), *more, '-pix_fmt', 'yuv420p', '-crf', '16', '-vf', ','.join(size + ['pad=ceil(iw/2)*2:ceil(ih/2)*2']), dst], check=True)


def _blender(d, count, dst, fps, scale, sound):
    """The same film from Blender's sequencer, in a scene of its own that is removed again. Standard view: the pictures are finished."""
    window = bpy.context.window; before = window.scene if window else None
    sc = bpy.data.scenes.new('joining'); images = set(bpy.data.images); sounds = set(bpy.data.sounds)
    try:
        ed = sc.sequence_editor_create(); strip = ed.strips.new_image('frames', os.path.join(d, '00000.png'), 1, 1)
        for i in range(1, count): strip.elements.append(f'{i:05d}.png')
        probe = bpy.data.images.load(os.path.join(d, '00000.png')); w, h = probe.size[:2]
        W, H = round(w * scale), round(h * scale); r = sc.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = W + W % 2, H + H % 2, 100      # H.264 takes even sides only
        if scale != 1: strip.transform.scale_x = strip.transform.scale_y = scale
        r.fps = max(1, round(fps)); r.fps_base = r.fps / fps; sc.frame_start, sc.frame_end = 1, count
        sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
        r.image_settings.media_type = 'VIDEO'; r.ffmpeg.format = 'MPEG4'; r.ffmpeg.codec = 'H264'; r.ffmpeg.constant_rate_factor = 'HIGH'
        if sound:
            ed.strips.new_sound('sound', sound, 2, 1)
            r.ffmpeg.audio_codec = 'AAC'; r.ffmpeg.audio_mixrate = 48000; r.ffmpeg.audio_channels = 'STEREO'
        r.filepath = os.path.abspath(dst)
        if window: window.scene = sc
        bpy.ops.render.render(animation=True, scene=sc.name)
    finally:
        if window: window.scene = before
        bpy.data.scenes.remove(sc)
        for new, kind in ((set(bpy.data.images) - images, bpy.data.images), (set(bpy.data.sounds) - sounds, bpy.data.sounds)):
            for x in new: kind.remove(x)
    if not os.path.isfile(dst) or not os.path.getsize(dst): raise ValueError(f"join: Blender {bpy.app.version_string} wrote no {os.path.basename(dst)}. Write .webp or .gif, or put the ffmpeg program on the path")
