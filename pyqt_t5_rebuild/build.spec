# -*- mode: python ; coding: utf-8 -*-

import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

project_root = os.path.dirname(os.path.abspath(SPEC))
models_dir = os.path.join(project_root, 'models')

transformers_datas = collect_data_files('transformers')
torch_datas = collect_data_files('torch')
tokenizers_datas = collect_data_files('tokenizers')
sentencepiece_datas = collect_data_files('sentencepiece')
safetensors_datas = collect_data_files('safetensors')

datas = [
    (os.path.join(project_root, 'ui'), 'ui'),
]

if os.path.exists(models_dir):
    datas.append((models_dir, 'models'))

datas.extend(transformers_datas)
datas.extend(torch_datas)
datas.extend(tokenizers_datas)
datas.extend(sentencepiece_datas)
datas.extend(safetensors_datas)

hiddenimports = [
    'transformers',
    'torch',
    'tokenizers',
    'PyQt6',
    'PyQt6.QtCore',
    'PyQt6.QtGui',
    'PyQt6.QtWidgets',
    'sentencepiece',
    'safetensors',
    'huggingface_hub',
    'requests',
    'tqdm',
    'numpy',
    'regex',
    'packaging',
    'filelock',
    'typing_extensions',
]

hiddenimports.extend(collect_submodules('transformers'))
hiddenimports.extend(collect_submodules('torch'))
hiddenimports.extend(collect_submodules('tokenizers'))

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[project_root],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'scipy',
        'pandas',
        'jupyter',
        'notebook',
        'IPython',
        'tkinter',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='LocalTranslator',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,  # 设置为False以隐藏控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(project_root, 'ui', 'logo.ico') if os.path.exists(os.path.join(project_root, 'ui', 'logo.ico')) else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='LocalTranslator',
)
