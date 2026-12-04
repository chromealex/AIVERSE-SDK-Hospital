"""Rasterize one local PDF page for the Hospital PNG import. Requires Poppler."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--page',type=int,default=1)
    args=parser.parse_args()
    if args.page<1 or args.output.suffix.lower()!='.png' or not args.pdf.is_file():
        parser.error('Choose an existing PDF, a positive page and a PNG destination')
    if args.output.exists():
        parser.error('Output already exists')
    program=shutil.which('pdftoppm')
    if not program:
        parser.error('Install Poppler (pdftoppm) for offline PDF rasterization')
    with tempfile.TemporaryDirectory() as tmp:
        prefix=Path(tmp)/'page'
        result=subprocess.run([program,'-f',str(args.page),'-l',str(args.page),'-singlefile','-scale-to','4096','-png',str(args.pdf.resolve()),str(prefix)],capture_output=True,timeout=60)
        raster=prefix.with_suffix('.png')
        if result.returncode or not raster.is_file():
            raise SystemExit('PDF page could not be rasterized')
        # Exclusive destination; never overwrite another source or result.
        with args.output.open('xb') as dst, raster.open('rb') as src:
            shutil.copyfileobj(src,dst)

if __name__=='__main__':
    main()
