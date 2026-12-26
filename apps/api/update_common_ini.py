ini_path = r"C:\Users\User\AppData\Roaming\MetaQuotes\Terminal\E7DB6AF1FE93F292652A5D3B98342601\config\common.ini"
try:
    with open(ini_path, "r", encoding="utf-16") as f:
        content = f.read()
    print("Read with utf-16 successfully!")
    idx = content.find("[Experts]")
    print(content[idx : idx + 150])

    # Replace
    content = content.replace("Enabled=0", "Enabled=1")
    content = content.replace("Api=0", "Api=1")
    with open(ini_path, "w", encoding="utf-16") as f:
        f.write(content)
    print("Successfully replaced Enabled=1 and Api=1 in common.ini!")
except Exception as e:
    print("Error:", e)
