import json
from pathlib import Path

VERSION_FILE = "version"
PYINSTALLER_VERSION_FILE = "version_info.txt"

def main():
    data = None
    current_version = '0.0.0.1'
    new_version = 'unknown'
    with open(VERSION_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    if data:
        current_version = data.get('ProductVersion', '0.0.0.1')
        parts = current_version.split('.')
        parts[-1] = str(int(parts[-1]) + 1)
        new_version = '.'.join(parts)
        data['FileVersion'] = new_version
        data['ProductVersion'] = new_version
        with open(VERSION_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        generate_pyinstaller_version_file(data)

    print(f"[VERSION] {current_version} → {new_version}")


def generate_pyinstaller_version_file(data):
    """
    Генерирует файл версии в формате, понятном для PyInstaller.
    """
    version_str = f"""# UTF-8
#
# For more details about fixed file info 'ffi' see:
# http://msdn.microsoft.com/en-us/library/ms646997.aspx
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({data.get('FileVersion', '0.0.0.0').replace('.', ', ')}),
    prodvers=({data.get('ProductVersion', '0.0.0.0').replace('.', ', ')}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
      StringTable(
        u'040904B0',
        [StringStruct(u'CompanyName', u'{data.get('CompanyName', 'Unknown')}'),
        StringStruct(u'FileDescription', u'{data.get('FileDescription', 'Unknown')}'),
        StringStruct(u'FileVersion', u'{data.get('FileVersion', '0.0.0.0')}'),
        StringStruct(u'InternalName', u'{data.get('InternalName', 'Unknown')}'),
        StringStruct(u'LegalCopyright', u'{data.get('LegalCopyright', 'Unknown')}'),
        StringStruct(u'OriginalFilename', u'{data.get('OriginalFilename', 'Unknown')}'),
        StringStruct(u'ProductName', u'{data.get('ProductName', 'Unknown')}'),
        StringStruct(u'ProductVersion', u'{data.get('ProductVersion', '0.0.0.0')}'),
        StringStruct(u'Assembly Version', u'{data.get('ProductVersion', '0.0.0.0')}')
        ])
      ]),
    VarFileInfo([VarStruct(u'Translation', [1033, 1200])])
  ]
)"""
    with open(PYINSTALLER_VERSION_FILE, "w", encoding="utf-8") as f:
        f.write(version_str)
    print(f"[PYINSTALLER] Version file generated: {PYINSTALLER_VERSION_FILE}")

if __name__ == "__main__":
    main()
