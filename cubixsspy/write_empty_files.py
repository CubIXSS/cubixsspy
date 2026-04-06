import sys
from astropy.wcs import WCS
from ndcube import NDCube
import numpy as np

from cubixsspy.data import load_template_header, write_ndcube_to_fits

prodcode = sys.argv[1]
if (len(prodcode)!=4):
    print("Product code must be 4 characters long, you entered " + prodcode)
    sys.exit(1)

if prodcode[0]=="S":
    data = np.arange(1024)
    wcs = WCS(naxis=1)
    wcs.wcs.cdelt = 0.1,
elif prodcode[0]=="M":
    data = np.arange(1024*1024).reshape([1024,1024])
    wcs = WCS(naxis=2)
    wcs.wcs.cdelt = [0.2,0.1]
else:
    print("Product code must begin with 'S' (for SASS) or 'M' (for MOXSI) and you entered " + prodcode)
    sys.exit(1)
header = load_template_header(prodcode)
cube = NDCube(data=data, meta=header, wcs=wcs)

write_ndcube_to_fits(cube, f"tester_{prodcode}.fits", overwrite=True)