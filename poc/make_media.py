"""Generate freely usable test video for the proof of concept (no third-party content).

    py -3 poc/make_media.py

ffmpeg's built-in test patterns (testsrc2 + a sine tone) are encoded to HLS with three
renditions (about 0.8, 1.6 and 3.2 Mbit/s), 4 s segments, MPEG-TS. Writes poc/media/ with
master.m3u8, <rendition>/index.m3u8, segments, and manifest.json (size and SHA-256 of every
segment and of every 256 KiB range, used by the acquisition proxy to verify integrity).
"""
import hashlib, json, subprocess, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent; OUT=ROOT/'media'; DUR=120; SEG=4; CHUNK=256*1024
RENDITIONS=[('360p',640,360,'800k'),('540p',960,540,'1600k'),('720p',1280,720,'3200k')]

def main():
    OUT.mkdir(exist_ok=True)
    for name,w,h,br in RENDITIONS:
        d=OUT/name; d.mkdir(exist_ok=True)
        cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i',f'testsrc2=size={w}x{h}:rate=30:duration={DUR}',
             '-f','lavfi','-i',f'sine=frequency=440:sample_rate=48000:duration={DUR}',
             '-c:v','libx264','-preset','veryfast','-profile:v','main','-b:v',br,'-maxrate',br,'-bufsize',br,'-g',str(30*SEG),'-keyint_min',str(30*SEG),
             '-sc_threshold','0','-c:a','aac','-b:a','96k','-f','hls','-hls_time',str(SEG),'-hls_playlist_type','vod',
             '-hls_segment_filename',str(d/'seg%03d.ts'),str(d/'index.m3u8')]
        subprocess.run(cmd,check=True)
    master=['#EXTM3U','#EXT-X-VERSION:3']
    for name,w,h,br in RENDITIONS:
        bw=int(br[:-1])*1000+96000
        master+=[f'#EXT-X-STREAM-INF:BANDWIDTH={bw},RESOLUTION={w}x{h},CODECS="avc1.4d401f,mp4a.40.2"',f'{name}/index.m3u8']
    (OUT/'master.m3u8').write_text('\n'.join(master)+'\n')
    man={}
    for p in sorted(OUT.rglob('*.ts')):
        b=p.read_bytes(); rel=p.relative_to(OUT).as_posix()
        man[rel]=dict(size=len(b),sha256=hashlib.sha256(b).hexdigest(),chunks=[hashlib.sha256(b[i:i+CHUNK]).hexdigest() for i in range(0,len(b),CHUNK)])
    (OUT/'manifest.json').write_text(json.dumps(dict(chunk=CHUNK,segment_s=SEG,segments=man),indent=0))
    tot=sum(v['size'] for v in man.values())
    print(f'{len(man)} segments, {tot/2**20:.1f} MiB -> {OUT}')

if __name__=='__main__': sys.exit(main())
