"""
测试运行脚本
"""
import sys
import os
import argparse
import subprocess
from pathlib import Path
from typing import List, Optional

from utils.logger import get_logger

logger = get_logger("RunTests")


def run_tests(test_paths: List[str] = None,
              env: str = "dev",
              headless: bool = True,
              slow_mo: int = 0,
              screenshot: bool = False,
              retry: int = 2,
              workers: int = 4,
              html_report: bool = True,
              **kwargs) -> int:
    """
    运行测试

    Args:
        test_paths: 测试路径列表
        env: 环境 (dev, test, prod)
        headless: 是否无头模式
        slow_mo: 操作延迟（毫秒）
        screenshot: 是否截图
        retry: 失败重试次数
        workers: 并行工作数
        html_report: 是否生成HTML报告
        **kwargs: 其他pytest参数

    Returns:
        退出码
    """
    # 构建pytest命令
    cmd = [
        "pytest",
        "-v",
        f"--env={env}",
        f"--retry={retry}",
    ]
    
    # 添加并行参数（pytest-xdist使用-n）
    if workers > 1:
        cmd.append(f"-n={workers}")

    if headless:
        cmd.append("--headless")

    if slow_mo > 0:
        cmd.append(f"--slow-mo={slow_mo}")

    if screenshot:
        cmd.append("--screenshot")

    if html_report:
        from config.settings import settings
        report_dir = settings.REPORTS_DIR / "html_reports"
        report_dir.mkdir(parents=True, exist_ok=True)

        import time
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        report_file = report_dir / f"report_{timestamp}.html"

        cmd.extend([
            "--html", str(report_file),
            "--self-contained-html",
        ])

    # 添加测试路径
    if test_paths:
        cmd.extend(test_paths)
    else:
        cmd.append("tests/")

    # 添加其他参数
    for key, value in kwargs.items():
        if value is True:
            cmd.append(f"--{key}")
        elif value is False:
            continue
        else:
            cmd.append(f"--{key}={value}")

    logger.info(f"运行测试命令: {' '.join(cmd)}")

    # 运行测试
    try:
        result = subprocess.run(cmd, check=False)
        return result.returncode
    except Exception as e:
        logger.error(f"运行测试失败: {e}")
        return 1


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description="运行自动化测试")

    parser.add_argument(
        "test_paths",
        nargs="*",
        default=["tests/"],
        help="测试路径（默认为 tests/）"
    )

    parser.add_argument(
        "--env",
        choices=["dev", "test", "prod"],
        default="dev",
        help="测试环境（默认：dev）"
    )

    parser.add_argument(
        "--headless",
        action="store_true",
        default=True,
        help="无头模式运行（默认：True）"
    )

    parser.add_argument(
        "--no-headless",
        dest="headless",
        action="store_false",
        help="非无头模式运行"
    )

    parser.add_argument(
        "--slow-mo",
        type=int,
        default=0,
        help="操作延迟（毫秒，默认：0）"
    )

    parser.add_argument(
        "--screenshot",
        action="store_true",
        default=False,
        help="启用截图（默认：False）"
    )

    parser.add_argument(
        "--retry",
        type=int,
        default=2,
        help="失败重试次数（默认：2）"
    )

    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="并行工作数（默认：4）"
    )

    parser.add_argument(
        "--no-html-report",
        dest="html_report",
        action="store_false",
        default=True,
        help="不生成HTML报告"
    )

    parser.add_argument(
        "--mark",
        help="只运行指定标记的测试"
    )

    parser.add_argument(
        "--skip-mark",
        help="跳过指定标记的测试"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="详细输出"
    )

    return parser.parse_args()


def main():
    """主函数"""
    args = parse_args()

    # 准备参数
    kwargs = {}
    if args.mark:
        kwargs["m"] = args.mark
    if args.skip_mark:
        kwargs["k"] = f"not {args.skip_mark}"
    if args.verbose:
        kwargs["v"] = True

    # 运行测试
    exit_code = run_tests(
        test_paths=args.test_paths,
        env=args.env,
        headless=args.headless,
        slow_mo=args.slow_mo,
        screenshot=args.screenshot,
        retry=args.retry,
        workers=args.workers,
        html_report=args.html_report,
        **kwargs
    )

    sys.exit(exit_code)


if __name__ == "__main__":
    main()