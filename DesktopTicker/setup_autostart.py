import os
import plistlib
import subprocess
import sys
import shutil

def resolve_python_path():
    python_candidates = [
        shutil.which("python3"),
        sys.executable,
        "/usr/local/bin/python3",
        "/opt/homebrew/bin/python3",
    ]

    for candidate in python_candidates:
        if candidate and os.path.exists(candidate):
            return os.path.realpath(candidate)

    return sys.executable

def setup_autostart():
    home_dir = os.path.expanduser("~")
    launch_agents_dir = os.path.join(home_dir, "Library", "LaunchAgents")
    plist_name = "com.lingg.desktopticker.plist"
    label_name = "com.lingg.desktopticker"
    plist_dest_path = os.path.join(launch_agents_dir, plist_name)
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.join(script_dir, "DesktopTicker")
    widget_script = os.path.join(project_dir, "widget.py")
    python_path = resolve_python_path()
    
    if not os.path.exists(widget_script):
        print(f"Error: widget.py not found at {widget_script}")
        return

    if not os.path.exists(python_path):
        print(f"Error: python3 not found at {python_path}")
        return
    
    if not os.path.exists(launch_agents_dir):
        try:
            os.makedirs(launch_agents_dir)
            print(f"Created directory: {launch_agents_dir}")
        except Exception as e:
            print(f"Error creating directory {launch_agents_dir}: {e}")
            return

    try:
        print("Checking/Installing dependencies (pyobjc-framework-Cocoa)...")
        subprocess.check_call([python_path, "-m", "pip", "install", "pyobjc-framework-Cocoa"])
    except subprocess.CalledProcessError as e:
        print(f"Warning: Failed to install pyobjc-framework-Cocoa. Dock icon hiding might not work. Error: {e}")

    plist_content = {
        "Label": label_name,
        "ProgramArguments": [python_path, widget_script],
        "EnvironmentVariables": {
            "PATH": f"{os.path.dirname(python_path)}:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "VECLIB_MAXIMUM_THREADS": "1",
            "NUMEXPR_NUM_THREADS": "1",
            "PYTHONUNBUFFERED": "1",
        },
        "ProcessType": "Interactive",
        "LimitLoadToSessionType": ["Aqua"],
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "ThrottleInterval": 10,
        "StandardOutPath": "/tmp/com.lingg.desktopticker.out",
        "StandardErrorPath": "/tmp/com.lingg.desktopticker.err"
    }
    
    try:
        with open(plist_dest_path, 'wb') as f:
            plistlib.dump(plist_content, f)
        print(f"Plist file created at: {plist_dest_path}")

        lint_result = subprocess.run(["plutil", "-lint", plist_dest_path], capture_output=True, text=True)
        if lint_result.returncode != 0:
            print(f"Invalid plist: {lint_result.stderr or lint_result.stdout}")
            return
        
        uid = os.getuid()
        service_target = f"gui/{uid}"
        subprocess.run(["launchctl", "bootout", service_target, plist_dest_path], capture_output=True, text=True)
        subprocess.run(["launchctl", "bootout", f"{service_target}/{label_name}"], capture_output=True, text=True)
        subprocess.run(["launchctl", "disable", f"{service_target}/{label_name}"], capture_output=True, text=True)
        subprocess.run(["launchctl", "enable", f"{service_target}/{label_name}"], capture_output=True, text=True)

        cmd = ["launchctl", "bootstrap", service_target, plist_dest_path]
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            subprocess.run(["launchctl", "kickstart", "-k", f"{service_target}/{label_name}"], capture_output=True, text=True)
            status = subprocess.run(["launchctl", "print", f"{service_target}/{label_name}"], capture_output=True, text=True)
            if status.returncode == 0:
                print("Successfully bootstrapped the service. The widget should start now.")
            else:
                print("Service loaded, but status check failed.")
                print(status.stderr or status.stdout)
        else:
            print(f"Failed to bootstrap service. Output: {result.stderr}")
            print("Trying legacy load...")
            cmd = ["launchctl", "load", plist_dest_path]
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode == 0:
                print("Successfully loaded the service.")
            else:
                print(f"Failed to load service. Output: {result.stderr}")

    except PermissionError:
        print("\nPermission denied when writing to ~/Library/LaunchAgents.")
        print("Please run this script from your terminal manually, or copy the plist file manually.")
        print("You can copy the plist file content from the script.")
    except Exception as e:
        print(f"\nAn error occurred: {e}")

if __name__ == "__main__":
    setup_autostart()
