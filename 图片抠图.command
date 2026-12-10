#!/bin/zsh
set -eu
BEN3_ROOT="${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$BEN3_ROOT"

if (( $# == 0 )); then
    if ! BEN3_SELECTION=$(/usr/bin/osascript <<'APPLESCRIPT'
set selectedFiles to choose file with prompt "选择要抠背景的图片（可多选）" of type {"png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"} with multiple selections allowed
set selectedPaths to {}
repeat with selectedFile in selectedFiles
    set end of selectedPaths to POSIX path of selectedFile
end repeat
set AppleScript's text item delimiters to linefeed
return selectedPaths as text
APPLESCRIPT
    ); then
        exit 0
    fi
    BEN3_INPUTS=("${(@f)BEN3_SELECTION}")
else
    BEN3_INPUTS=("$@")
fi

if "$BEN3_ROOT/.venv/bin/python" "$BEN3_ROOT/run_ben3.py" "${BEN3_INPUTS[@]}"; then
    /usr/bin/open "$BEN3_ROOT/outputs"
else
    print '\n处理失败，请查看上方错误。'
fi
print '\n按回车关闭窗口。'
read -r BEN3_REPLY || true
