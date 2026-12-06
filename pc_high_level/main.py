"""
main.py - Diem khoi chay chuong trinh dieu khien PC (viet theo huong thu tuc).
"""

import argparse

from cli_app import RobotCLIApp


def main():
    parser = argparse.ArgumentParser(description="6-DOF Robot Arm CLI (CMD / PowerShell)")
    parser.add_argument("--port", default=None, help="Cong COM ket noi ESP32 (VD: COM5)")
    args = parser.parse_args()

    app = RobotCLIApp(auto_port=args.port)
    app.run()


if __name__ == "__main__":
    main()
