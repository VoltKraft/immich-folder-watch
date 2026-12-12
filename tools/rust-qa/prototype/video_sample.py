"""Generate and validate the synthetic MP4 shared by both native HTTPS desktop trials."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


NAME = 'prototype-camera.mp4'


def inspect(path):
    info = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'format=format_name,duration:stream=codec_type,codec_name,width,height,nb_frames', '-of','json',path]))
    stream, = info['streams']
    assert 'mp4' in info['format']['format_name'].split(',') and float(info['format']['duration']) == 6
    assert stream == dict(codec_name='mpeg4',codec_type='video',width=1280,height=720,nb_frames='150')
    assert 2*1024**2 < path.stat().st_size < 12*1024**2
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-threads','1','-i',path,'-f','null','-'],check=True)
    with path.open('rb') as video:
        sha = hashlib.file_digest(video,'sha256').hexdigest()
    return dict(name=path.name,bytes=path.stat().st_size,sha256=sha,ffprobe=info,allFramesDecoded=True)


def create(folder):
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    path, receipt = folder/NAME, folder/'video.json'
    if path.exists() or receipt.exists():
        existing = inspect(path)
        assert json.loads(receipt.read_text()) == existing
        return existing
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        generated = Path(temp)/NAME
        subprocess.run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i','testsrc2=size=1280x720:rate=25',
                        '-frames:v','150','-c:v','mpeg4','-threads','1','-q:v','3','-pix_fmt','yuv420p',
                        '-map_metadata','-1','-fflags','+bitexact','-flags:v','+bitexact','-movflags','+faststart',generated],check=True)
        result = inspect(generated)
        generated.rename(path)
        receipt.write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    print(json.dumps(create(parser.parse_args().directory),indent=2))
