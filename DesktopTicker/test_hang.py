import os
import time

icloud_base = os.path.expanduser("~/Library/Mobile Documents/iCloud~md~obsidian/Documents/expe/myKW/1.Everyday")

print("Writing to:", icloud_base)
try:
    test_file = os.path.join(icloud_base, "test.md")
    print("Opening file...")
    with open(test_file, "w") as f:
        print("Writing...")
        f.write("test")
    print("Done writing.")
except Exception as e:
    print("Exception:", e)
