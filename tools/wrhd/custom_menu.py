#!/usr/bin/env python3
"""Put your own footage on the Curse of the Were-Rabbit Recompiled main menu.

usage: custom_menu.py clip1.mp4 [clip2.mp4 ...]     replace the menu video with these clips, played in order
       custom_menu.py --restore                     put the upscaled original back

The runtime recognises the menu movie (202n.fmv) by each frame's fingerprint (sig.bin) and draws fNNNNN.jpg in its
place, with hNNNNN.jpg between frames on a 60 Hz display. So the menu shows whatever those files hold: frame N of the
original becomes frame N of your video. The original is 2441 frames at 30 fps (81.4 s) and loops there, so your clips
are cut or looped to exactly 81.4 s at 60 fps (f = even frames, h = odd frames). Make the end flow into the start for
a seamless loop. The game starts the menu at a different point each launch, so it will start mid-video.

The menu movie is anamorphic: 16:9 squeezed into 4:3. Record at 16:9 (any size); frames are stored squeezed at
1920x1440 and the game stretches them back to 16:9.
"""
import glob, os, shutil, subprocess, sys, tempfile

import os; ROOT=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))  # repo root
GAME = ROOT+'/out/build/win/textures'
DEST = GAME + '/movies/202n'
ORIG = GAME + '/movies_original/202n'  # outside movies/, so the runtime does not list it as a second movie
FRAMES = 2441                          # original frame count (sig.bin); we write 2 per frame (f + h)
W, H = 1920, 1440


def frames(d, pat):
    return sorted(glob.glob(os.path.join(d, pat)))


def move_frames(src, dst):
    os.makedirs(dst, exist_ok=True)
    for f in frames(src, '[fh][0-9]*.jpg'):
        os.replace(f, os.path.join(dst, os.path.basename(f)))


def restore():
    if not os.path.isdir(ORIG):
        sys.exit('no original frames saved in ' + ORIG)
    for f in frames(DEST, '[fh][0-9]*.jpg'):
        os.remove(f)
    move_frames(ORIG, DEST)
    shutil.rmtree(os.path.dirname(ORIG))
    print('original menu video restored')


def build(clips):
    for c in clips:
        if not os.path.isfile(c):
            sys.exit('not a file: ' + c)
    if not os.path.isfile(DEST + '/sig.bin'):
        sys.exit('missing ' + DEST + '/sig.bin (the HD menu movie must be installed first)')
    with tempfile.TemporaryDirectory(dir=os.path.dirname(GAME)) as tmp:
        # every clip scaled to the squeezed size and resampled to 60 fps, then joined; audio dropped
        args = ['ffmpeg', '-v', 'error', '-stats']
        for c in clips:
            args += ['-i', c]
        parts = ''.join('[%d:v]scale=%d:%d:flags=lanczos,setsar=1,fps=60[v%d];' % (i, W, H, i) for i in range(len(clips)))
        joined = ''.join('[v%d]' % i for i in range(len(clips)))
        args += ['-filter_complex', parts + joined + 'concat=n=%d:v=1:a=0[out]' % len(clips), '-map', '[out]',
                 '-frames:v', str(FRAMES * 2), '-q:v', '2', tmp + '/%06d.jpg']
        subprocess.run(args, check=True)
        src = frames(tmp, '*.jpg')
        if not src:
            sys.exit('ffmpeg gave no frames')
        if len(src) < FRAMES * 2:
            print('clips are %.1f s, looped to fill %.1f s' % (len(src) / 60, FRAMES / 30))
        if not os.path.isdir(ORIG):  # first time: keep the original frames
            move_frames(DEST, ORIG)
        else:
            for f in frames(DEST, '[fh][0-9]*.jpg'):
                os.remove(f)
        for i in range(FRAMES * 2):
            name = ('f%05d.jpg' if i % 2 == 0 else 'h%05d.jpg') % (i // 2)
            s = src[i % len(src)]
            if i < len(src):
                os.replace(s, os.path.join(DEST, name))
            else:  # looping: the first pass already moved this file, take it from DEST
                j = i % len(src)
                shutil.copyfile(os.path.join(DEST, ('f%05d.jpg' if j % 2 == 0 else 'h%05d.jpg') % (j // 2)),
                                os.path.join(DEST, name))
    print('menu video replaced: %d frames in %s (originals kept in %s)' % (FRAMES * 2, DEST, ORIG))


if __name__ == '__main__':
    if sys.argv[1:] == ['--restore']:
        restore()
    elif len(sys.argv) > 1 and not sys.argv[1].startswith('-'):
        build(sys.argv[1:])
    else:
        sys.exit(__doc__)
