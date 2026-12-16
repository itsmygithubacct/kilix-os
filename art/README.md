# Boot picture sources

`kitten.svg` and `wordmark.svg` are the editable sources of the Plymouth theme
in `plymouth/kilix-os`. The kitten is an original drawing of the Kilix fire
kitten. The wordmark is the text `kilix-os` as outlines, set in Quicksand Bold
(SIL Open Font License 1.1). No font file is included.

`python3 render.py` rebuilds the theme's images, and `python3 render.py --check`
compares them without writing. On Debian 13 it needs `python3-pil`,
`python3-cairo`, `python3-gi`, `python3-gi-cairo` and `gir1.2-rsvg-2.0`.
