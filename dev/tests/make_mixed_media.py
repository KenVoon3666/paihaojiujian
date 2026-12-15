"""Generate the mixed-orientation test set in dev/tests/media/mixed/.

Every clip and photo has the same orientation markers, so a test can check
that it was drawn the right way up:
  - a red bar along the TOP edge
  - a blue bar along the LEFT edge
  - a big label with the file name in the middle
Videos also have a moving white circle so frozen frames can be detected.

Files (w x h as displayed):
  v_916.mp4        720x1280  portrait video
  v_916b.mp4       720x1280  second portrait video (different colour)
  v_169.mp4        1280x720  landscape video
  v_169b.mp4       1280x720  second landscape video
  v_11.mp4         720x720   square video
  v_hi_916.mp4     1080x1920 portrait, higher resolution
  v_lo_169.webm    640x360   landscape, low resolution, WebM (duration often reported as Infinity)
  v_rot90.mp4      coded 640x360 + rotation metadata 90 deg -> displays 360x640 portrait
  p_portrait.jpg   900x1200  portrait photo
  p_land.jpg       1600x900  landscape photo
  p_exif6.jpg      stored 1200x900 + EXIF orientation 6 -> displays 900x1200 portrait
  broken.mp4       random bytes (malformed file)

Run once: ~/.venvs/phj/bin/python make_mixed_media.py
"""
import asyncio, base64, os, struct, pathlib
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / 'dev/tests/media/mixed'
OUT.mkdir(parents=True, exist_ok=True)

JS_DRAW = r"""
window.drawMarked=(x,w,h,col,label,t)=>{
  x.fillStyle=col;x.fillRect(0,0,w,h);
  const b=Math.round(Math.min(w,h)*0.06);
  x.fillStyle='#ff0000';x.fillRect(0,0,w,b);          // top = red
  x.fillStyle='#0000ff';x.fillRect(0,b,b,h-b);        // left = blue
  x.fillStyle='#ffffff';x.font=`bold ${Math.round(Math.min(w,h)*0.09)}px sans-serif`;
  x.textAlign='center';x.textBaseline='middle';x.fillText(label,w/2,h/2);
  if(t!=null){x.beginPath();x.arc(w*0.2+w*0.6*((t%2)/2),h*0.75,Math.min(w,h)*0.07,0,7);x.fill()}
};
window.makeVideo=async(w,h,col,label,secs,mime)=>{
  const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');
  const st=c.captureStream(30);
  // silent audio track so the files look like phone clips
  const ac=new AudioContext();const o=ac.createOscillator();const gn=ac.createGain();gn.gain.value=0.02;const d=ac.createMediaStreamDestination();o.connect(gn).connect(d);o.start();
  const ms=new MediaStream([...st.getVideoTracks(),...d.stream.getAudioTracks()]);
  const rec=new MediaRecorder(ms,{mimeType:mime,videoBitsPerSecond:2e6});const ch=[];rec.ondataavailable=e=>e.data.size&&ch.push(e.data);
  const done=new Promise(r=>rec.onstop=r);rec.start(200);const t0=performance.now();
  await new Promise(res=>{const tick=()=>{const t=(performance.now()-t0)/1000;drawMarked(x,w,h,col,label,t);if(t>=secs){res();return}requestAnimationFrame(tick)};tick()});
  rec.stop();await done;o.stop();
  const b=new Blob(ch,{type:mime});const buf=new Uint8Array(await b.arrayBuffer());let s='';for(let i=0;i<buf.length;i+=32768)s+=String.fromCharCode(...buf.subarray(i,i+32768));return btoa(s);
};
window.makePhoto=async(w,h,col,label)=>{const c=document.createElement('canvas');c.width=w;c.height=h;drawMarked(c.getContext('2d'),w,h,col,label,null);
  const u=c.toDataURL('image/jpeg',0.9);return u.split(',')[1]};
"""

def patch_rotation(data: bytes, deg: int) -> bytes:
    """Set the video track's tkhd matrix to rotate by deg (90/180/270)."""
    a, b, c, d = {90: (0, 1, -1, 0), 180: (-1, 0, 0, -1), 270: (0, -1, 1, 0)}[deg]
    buf = bytearray(data)
    def boxes(start, end):
        i = start
        while i + 8 <= end:
            size, typ = struct.unpack('>I4s', buf[i:i+8])
            hdr = 8
            if size == 1:
                size = struct.unpack('>Q', buf[i+8:i+16])[0]; hdr = 16
            elif size == 0:
                size = end - i
            yield i, size, typ, hdr
            i += size
    done = False
    for i, size, typ, hdr in boxes(0, len(buf)):
        if typ != b'moov':
            continue
        for ti, tsize, ttyp, thdr in boxes(i+hdr, i+size):
            if ttyp != b'trak':
                continue
            # is it the video track? look for hdlr 'vide'
            if b'vide' not in bytes(buf[ti:ti+tsize]):
                continue
            for ki, ksize, ktyp, khdr in boxes(ti+thdr, ti+tsize):
                if ktyp != b'tkhd':
                    continue
                p = ki + khdr
                ver = buf[p]
                mat = p + 4 + (32 if ver == 1 else 20) + 8 + 2 + 2 + 2 + 2
                fx = lambda v: struct.pack('>i', v << 16)
                buf[mat:mat+36] = fx(a) + fx(b) + struct.pack('>i', 0) + fx(c) + fx(d) + struct.pack('>i', 0) + struct.pack('>iii', 0, 0, 1 << 30)
                done = True
    if not done:
        raise SystemExit('could not find tkhd to patch')
    return bytes(buf)

def add_exif_orientation(jpg: bytes, orient: int) -> bytes:
    """Insert a minimal EXIF APP1 segment carrying only the Orientation tag."""
    tiff = b'MM\x00\x2a' + struct.pack('>I', 8) + struct.pack('>H', 1) + struct.pack('>HHIHH', 0x0112, 3, 1, orient, 0) + struct.pack('>I', 0)
    app1 = b'Exif\x00\x00' + tiff
    seg = b'\xff\xe1' + struct.pack('>H', len(app1) + 2) + app1
    assert jpg[:2] == b'\xff\xd8'
    return jpg[:2] + seg + jpg[2:]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required'])
        pg = await b.new_page()
        await pg.goto('about:blank'); await pg.add_script_tag(content=JS_DRAW)
        mp4 = 'video/mp4;codecs=avc1.42E01E,mp4a.40.2'
        ok = await pg.evaluate(f"MediaRecorder.isTypeSupported('{mp4}')")
        if not ok:
            mp4 = 'video/mp4'
        vids = [('v_916.mp4', 720, 1280, '#2e7d32', '916 A', mp4),
                ('v_916b.mp4', 720, 1280, '#6a1b9a', '916 B', mp4),
                ('v_169.mp4', 1280, 720, '#ef6c00', '169 A', mp4),
                ('v_169b.mp4', 1280, 720, '#00838f', '169 B', mp4),
                ('v_11.mp4', 720, 720, '#5d4037', 'SQ', mp4),
                ('v_hi_916.mp4', 1080, 1920, '#283593', 'HI 916', mp4),
                ('v_lo_169.webm', 640, 360, '#827717', 'LO 169', 'video/webm;codecs=vp8,opus'),
                ('v_rot90_src.mp4', 640, 360, '#ad1457', 'ROT', mp4)]
        for name, w, h, col, label, mime in vids:
            if name.startswith('v_rot90'):
                # draw the content already turned 90 deg anticlockwise, so that the
                # 90 deg clockwise rotation metadata shows it upright as 360x640
                pass
            data = base64.b64decode(await pg.evaluate('([w,h,c,l,m])=>makeVideo(w,h,c,l,4,m)', [w, h, col, label, mime]))
            (OUT / name).write_bytes(data); print('wrote', name, len(data))
        # rotated clip: record an upright 360x640 picture, then store it coded as 640x360
        # by drawing it rotated 90 deg anticlockwise, and mark the track as "rotate 90 cw".
        rot = base64.b64decode(await pg.evaluate("""async()=>{
          const W=640,H=360,c=document.createElement('canvas');c.width=W;c.height=H;const x=c.getContext('2d');
          const up=document.createElement('canvas');up.width=360;up.height=640;const ux=up.getContext('2d');
          const st=c.captureStream(30);const rec=new MediaRecorder(st,{mimeType:'%s',videoBitsPerSecond:2e6});const ch=[];rec.ondataavailable=e=>e.data.size&&ch.push(e.data);
          const done=new Promise(r=>rec.onstop=r);rec.start(200);const t0=performance.now();
          await new Promise(res=>{const tick=()=>{const t=(performance.now()-t0)/1000;drawMarked(ux,360,640,'#ad1457','ROT',t);
            x.save();x.translate(0,H);x.rotate(-Math.PI/2);x.drawImage(up,0,0);x.restore();if(t>=4){res();return}requestAnimationFrame(tick)};tick()});
          rec.stop();await done;const buf=new Uint8Array(await new Blob(ch).arrayBuffer());let s='';for(let i=0;i<buf.length;i+=32768)s+=String.fromCharCode(...buf.subarray(i,i+32768));return btoa(s)}""" % mp4))
        (OUT / 'v_rot90.mp4').write_bytes(patch_rotation(rot, 90)); print('wrote v_rot90.mp4')
        os.remove(OUT / 'v_rot90_src.mp4')
        for name, w, h, col, label in [('p_portrait.jpg', 900, 1200, '#1565c0', 'PHOTO P'), ('p_land.jpg', 1600, 900, '#c62828', 'PHOTO L')]:
            (OUT / name).write_bytes(base64.b64decode(await pg.evaluate('([w,h,c,l])=>makePhoto(w,h,c,l)', [w, h, col, label]))); print('wrote', name)
        # EXIF 6 = "rotate 90 cw to display": store the upright 900x1200 picture turned anticlockwise as 1200x900
        raw = base64.b64decode(await pg.evaluate("""()=>{const up=document.createElement('canvas');up.width=900;up.height=1200;drawMarked(up.getContext('2d'),900,1200,'#455a64','EXIF6',null);
          const c=document.createElement('canvas');c.width=1200;c.height=900;const x=c.getContext('2d');x.translate(0,900);x.rotate(-Math.PI/2);x.drawImage(up,0,0);return c.toDataURL('image/jpeg',0.9).split(',')[1]}"""))
        (OUT / 'p_exif6.jpg').write_bytes(add_exif_orientation(raw, 6)); print('wrote p_exif6.jpg')
        (OUT / 'broken.mp4').write_bytes(b'\x00\x00\x00\x18ftypmp42' + os.urandom(20000)); print('wrote broken.mp4')
        await b.close()

asyncio.run(main())
