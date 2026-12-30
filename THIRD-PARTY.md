# Third-party software

Hype's own code is under the [MIT License](LICENSE). `Hype-Setup.exe` also carries these, each under its own license. The license texts are in the installed folder, in `runtime\LICENSE.txt` and in the `*.dist-info` folders of `runtime\Lib\site-packages`.

| Software | License |
|---|---|
| [Python](https://www.python.org) | PSF License |
| [Qt](https://www.qt.io) and [PySide6 / Shiboken6](https://doc.qt.io/qtforpython-6/) | LGPL v3 |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [CTranslate2](https://github.com/OpenNMT/CTranslate2) | MIT |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) | MIT |
| [NumPy](https://numpy.org), [psutil](https://github.com/giampaolo/psutil) | BSD |
| [Pillow](https://python-pillow.github.io) | MIT-CMU |
| [pywin32](https://github.com/mhammond/pywin32) | PSF License |
| [comtypes](https://github.com/enthought/comtypes) | MIT |
| [tokenizers](https://github.com/huggingface/tokenizers), [huggingface_hub](https://github.com/huggingface/huggingface_hub) | Apache 2.0 |

These libraries are ordinary, separate files in the installed folder, so you can replace them with your own builds. `installer/build.py` shows how the package is put together.

The speech model is not included. Hype asks before it downloads it.
