# -*- coding: utf-8 -*-
"""
Excel 测试用例格式自动化校验工具
- 校验必填项：用例ID、测试点、预期结果
- 校验优先级仅允许：高/中/低
- 输出校验报告（总用例数、异常数、异常行号及原因）

运行方式（新手）：
  1. 安装依赖：pip install pandas openpyxl  或  pip install -r requirements.txt
  2. 在命令行执行：python excel_testcase_validator.py
  3. 有界面时：点击「选择 Excel 文件并校验」选文件；无 tkinter 时：按提示输入 Excel 路径
"""

import os
import sys
import time
from pathlib import Path
from typing import List, Dict, Tuple

import pandas as pd

# 命令行单实例锁：避免多次运行导致多进程输出交错在同一终端
_CLI_LOCK_SEC = 60  # 锁有效期（秒），超时视为上次异常退出遗留

# ========== 常量：必填列名与优先级合法值 ==========
REQUIRED_COLUMNS = ["用例ID", "测试点", "预期结果"]  # 必填列，不能为空
PRIORITY_COLUMN = "优先级"
ALLOWED_PRIORITY = {"高", "中", "低"}


def read_excel(file_path: str) -> pd.DataFrame:
    """
    使用 pandas 读取 Excel 文件（第一个工作表）。
    支持 .xlsx（需 openpyxl）、.xls（需 xlrd，可选）。
    """
    path = Path(file_path)
    if path.suffix.lower() == ".xlsx":
        df = pd.read_excel(file_path, engine="openpyxl", sheet_name=0)
    else:
        df = pd.read_excel(file_path, sheet_name=0)
    return df


def validate_dataframe(df: pd.DataFrame) -> Tuple[List[Dict], int]:
    """
    校验 DataFrame：
    - 必填列存在且对应单元格非空（空字符串、NaN 视为空）
    - 优先级列仅允许：高/中/低
    返回：(异常记录列表，总行数)
    异常记录格式：{"row": 行号(从1起,含表头则为Excel行号), "reasons": [原因1, 原因2, ...]}
    """
    # 统一列名为字符串并去除首尾空格，便于匹配
    df.columns = [str(c).strip() for c in df.columns]
    total_rows = len(df)
    errors = []  # 每行可能有多条原因

    # 检查必填列是否存在
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        return [
            {
                "row": 1,
                "reasons": [f"缺少必填列：{', '.join(missing_cols)}"],
            }
        ], total_rows

    # 是否校验优先级（若存在该列则校验）
    has_priority = PRIORITY_COLUMN in df.columns

    def is_empty(val):
        """判断单元格是否为空（NaN、空字符串、仅空格）"""
        if pd.isna(val):
            return True
        if isinstance(val, str) and val.strip() == "":
            return True
        return False

    for i in range(total_rows):
        excel_row = i + 2  # Excel 中第 1 行是表头，数据从第 2 行开始
        row_errors = []

        # 1. 必填项不能为空
        for col in REQUIRED_COLUMNS:
            val = df.iloc[i][col]
            if is_empty(val):
                row_errors.append(f"「{col}」不能为空")

        # 2. 优先级仅允许 高/中/低
        if has_priority:
            val = df.iloc[i][PRIORITY_COLUMN]
            if not is_empty(val):
                # 转字符串并去空格后判断
                s = str(val).strip()
                if s not in ALLOWED_PRIORITY:
                    row_errors.append(
                        f"「{PRIORITY_COLUMN}」仅支持填写：高/中/低，当前为：「{s}」"
                    )
            # 若优先级为空，是否算错？需求未说必填，这里只校验“若填了则必须是高/中/低”

        if row_errors:
            # 同一行内原因去重（保持顺序）
            reasons_dedup = list(dict.fromkeys(row_errors))
            errors.append({"row": excel_row, "reasons": reasons_dedup})

    return errors, total_rows


def _deduplicate_errors(errors: list) -> list:
    """
    异常列表去重：按行号合并，同一行只保留一条，原因列表去重后合并。
    """
    row_to_reasons = {}
    for item in errors:
        row = item["row"]
        reasons = list(dict.fromkeys(item["reasons"]))
        if row not in row_to_reasons:
            row_to_reasons[row] = []
        for r in reasons:
            if r not in row_to_reasons[row]:
                row_to_reasons[row].append(r)
    return [{"row": row, "reasons": row_to_reasons[row]} for row in sorted(row_to_reasons)]


def build_report(file_path: str, errors: list, total_rows: int) -> str:
    """
    生成校验报告文本：总用例数、异常用例数、异常行号及具体原因（已去重）。
    """
    errors = _deduplicate_errors(errors)
    lines = [
        "========== Excel 测试用例校验报告 ==========",
        f"文件：{file_path}",
        f"总用例数：{total_rows}",
        f"异常用例数：{len(errors)}",
        "",
    ]
    if not errors:
        lines.append("全部通过，无异常。")
        return "\n".join(lines)

    lines.append("---------- 异常明细 ----------")
    for item in errors:
        row = item["row"]
        reasons = item["reasons"]
        lines.append(f"  行号 {row}：")
        for r in reasons:
            lines.append(f"    - {r}")
        lines.append("")
    return "\n".join(lines)


def validate_file_and_build_report(file_path: str) -> str:
    """
    统一入口：读取 Excel、校验、返回报告文本（不依赖界面）。
    用于界面展示或命令行打印。
    """
    try:
        df = read_excel(file_path)
    except Exception as e:
        return (
            f"读取文件失败：{e}\n"
            "请确认：1) 文件未被其他程序占用  2) 已安装 openpyxl：pip install openpyxl"
        )
    if df.empty:
        return "表格为空，无数据可校验。"
    errors, total_rows = validate_dataframe(df)
    return build_report(file_path, errors, total_rows)


def _cli_lock_path() -> Path:
    """单实例锁文件路径（放在系统临时目录）。"""
    base = os.environ.get("TEMP", os.environ.get("TMP", "."))
    return Path(base) / "excel_testcase_validator_cli.lock"


def _cli_try_acquire_lock() -> bool:
    """尝试获取 CLI 单实例锁。返回 True 表示获得锁，False 表示已有实例在运行。"""
    lock_path = _cli_lock_path()
    try:
        if lock_path.exists():
            try:
                mtime = lock_path.stat().st_mtime
                if time.time() - mtime < _CLI_LOCK_SEC:
                    return False  # 锁未过期，视为已有实例
            except OSError:
                pass
        lock_path.write_text(str(time.time()), encoding="utf-8")
        return True
    except OSError:
        return True  # 无法写锁时仍允许运行，避免锁文件权限导致无法使用


def _cli_release_lock() -> None:
    """释放 CLI 单实例锁（删除锁文件）。"""
    try:
        _cli_lock_path().unlink(missing_ok=True)
    except OSError:
        pass


def run_cli() -> None:
    """
    命令行模式：无 tkinter 时使用，提示输入 Excel 路径并在控制台输出报告。
    使用单实例锁，避免同一终端内多次启动导致输出交错重复。
    """
    if not _cli_try_acquire_lock():
        print("已有校验任务在运行或刚结束，请勿重复执行。稍后再试或等待约 1 分钟。", file=sys.stderr)
        sys.exit(1)
    try:
        print("当前环境无图形界面，使用命令行模式。")
        print("校验规则：用例ID、测试点、预期结果为必填；优先级仅允许：高/中/低\n")
        path = input("请输入 Excel 文件路径（可拖入文件后回车）：").strip().strip('"')
        if not path:
            print("未输入路径，已退出。")
            return
        report = validate_file_and_build_report(path)
        print("\n" + report)
        print("\n校验完成，脚本已退出。")
    finally:
        _cli_release_lock()


def main() -> None:
    """
    优先尝试启动图形界面；若本机无 tkinter 则自动改为命令行模式。
    """
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, scrolledtext
    except ModuleNotFoundError:
        run_cli()
        return

    # ---------- 以下为图形界面逻辑（仅当 tkinter 可用时执行） ----------
    # 防抖：记录上次点击时间，避免关闭文件对话框后按钮收到“回弹”事件导致重复打开对话框
    last_click_time = [0.0]
    DEBOUNCE_SEC = 0.3

    def run_validation(report_widget, file_path: str) -> None:
        report_widget.delete("1.0", tk.END)
        report_widget.insert(tk.END, validate_file_and_build_report(file_path))

    def choose_file_and_validate(report_widget) -> None:
        now = time.time()
        if now - last_click_time[0] < DEBOUNCE_SEC:
            return  # 防抖：短时间内不重复响应，避免“自动再执行一次”
        last_click_time[0] = now
        path = filedialog.askopenfilename(
            title="选择要校验的 Excel 测试用例文件",
            filetypes=[
                ("Excel 文件", "*.xlsx *.xls"),
                ("Excel 2007+", "*.xlsx"),
                ("Excel 97-2003", "*.xls"),
                ("所有文件", "*.*"),
            ],
        )
        if path:
            run_validation(report_widget, path)

    root = tk.Tk()
    root.title("Excel 测试用例格式校验工具")
    root.geometry("700x500")
    root.minsize(500, 400)

    tip = ttk.Label(
        root,
        text="校验规则：用例ID、测试点、预期结果为必填；优先级仅允许：高/中/低",
        wraplength=650,
    )
    tip.pack(pady=8)

    btn_frame = ttk.Frame(root)
    btn_frame.pack(pady=5)
    report_text = scrolledtext.ScrolledText(
        root, wrap=tk.WORD, font=("Consolas", 10), height=22
    )
    report_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

    ttk.Button(
        btn_frame,
        text="选择 Excel 文件并校验",
        command=lambda: choose_file_and_validate(report_text),
    ).pack(side=tk.LEFT, padx=5)

    report_text.insert(
        tk.END,
        "请点击「选择 Excel 文件并校验」上传测试用例文件，校验结果将显示在此处。\n",
    )

    root.mainloop()


if __name__ == "__main__":
    main()
