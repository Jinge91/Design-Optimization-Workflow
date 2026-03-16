# Create CAD in FreeCAD with GUI and use built-in spreadsheet to parametrize the dimensions of geometry 
# In this case, there are 2 inputs in this function:
# 1 - path of CAD file (here cadfile = r"C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\Coldplate_spreadsheet.FCStd")
# 2 - width of channel (0.5mm, 1mm or ect.)
# 
# This function is not suitable for any FreeCAD CAD, need to fine tune the parameters in section: ** # ---- table of parameters ----- **
# If change the parameters in the section, they should be conincident to the parameters of spearsheet in FreeCAD CAD file



def coldplate_size(cadfile, channelwidth):

    import subprocess
    import os
    import sys
    import tkinter as tk
    from tkinter import filedialog
    import textwrap 

    # --- 1. 设置路径 ---
    fc_cmd = r"C:\Users\lichengd\AppData\Local\Programs\FreeCAD 1.0\bin\freecadcmd.exe"  # no GUI 
    # fc_cmd = r"C:\Users\lichengd\AppData\Local\Programs\FreeCAD 1.0\bin\freecad.exe"   # with GUI
    
    cad_file = cadfile


    # # -------------- 输出路径和CAD名字 -----------------
    # 1. 获取文件夹路径
    dir_name = os.path.dirname(cad_file)
    # 2. 获取文件名(不带后缀)
    base_name = os.path.splitext(os.path.basename(cad_file))[0]
    # 3. 拼接新路径: 文件夹 + "Export_" + 文件名 + ".step"
    step_file = os.path.join(dir_name, "Export_" + base_name + ".step")


    # ---- table of parameters -----
    # result of Optimization will change the values here
    total_len = 15 # mm
    gap = (15 - (channelwidth * 7))/8
    center2center = gap + channelwidth
    edge2center = gap + 0.5 * channelwidth

    params_to_update = {"channelwidth":channelwidth, 
                        "edge2center":edge2center, 
                        "center2center":center2center}
    


    # --- path check ---
    if not os.path.exists(fc_cmd):
        print(f"❌ 错误: 找不到 FreeCAD 程序文件: {fc_cmd}")
        sys.exit(1)


    # --- 2. 准备要让 FreeCAD 执行的代码 ---
    # In Python 3.11, you cannot write backslashes inside the curly braces {} of an f-string.
    # Therefore, need to process the path format correctly externally (replace \ with /).
    # 在 Python 3.11 中，不能在 f-string 的 {} 里写反斜杠。
    # 所以需要在外部先处理好路径格式 (把 \ 换成 /)
    cad_file_fixed = cad_file.replace('\\', '/')
    step_file_fixed = step_file.replace('\\', '/')

    # worker—_code will be pass in FreeCAD, and runned by FreeCAD's python console
    #              用来导入进FreeCAD的python终端里，然后再内部运行代码 

    worker_code = f"""
    import FreeCAD
    import Import

    print(">> FreeCAD: start CAD modification...")

    try:
        # 1. Open doc 打开文档
        doc = FreeCAD.openDocument(r"{cad_file_fixed}")
        
        # 2. obtain Spreadsheet 获取 Spreadsheet 对象
        if hasattr(doc, "Spreadsheet"):
            sheet = doc.Spreadsheet
            print(f">> found spreadsheet: {{sheet.Label}} (internal ID: {{sheet.Name}})")
            
            # 3. change the values in spreadsheet
            # 这里的 params 字典是从外部脚本注入进来的
            # Python 的 f-string 会自动把上面的 params_to_update 字典转换成字符串形式注入这里
            # 例如: {{'channelwidth': 5.0, 'edge2center': 3.0}}
            params = {params_to_update}
            
            for param_name, new_value in params.items():
                print(f">> 正在将 modifiying {{param_name}} 修改为 to {{new_value}} ...")
                # 尝试设置每个参数
                try:
                    sheet.set(param_name, str(new_value))
                except Exception as e:
                    print(f"   ⚠️ 警告: 设置 {{param_name}} 失败，可能是别名不存在。错误: {{e}}")
            
            # 4. 重算并保存
            doc.recompute()
            doc.save()
            print(">> FreeCAD: all modification completed, file saved! 所有修改完成，文件已保存！")
        else:
            print(">> ❌ 错误: 文档中找不到名为 'Spreadsheet' 的对象。")

        # 3. 导出 STEP (独立步骤)
        print("exporting .STEP file")
        output_step = r"{step_file_fixed}"

        body_obj = doc.getObject("Body")
        if body_obj is not None:
            Import.export([body_obj], output_step)
            print(f">> 导出成功 export to: {{output_step}}")
        else:
            print(">> 失败: 找不到名为 'Body' 的实体，无法导出。")
            # 调试：列出所有能找到的名字，看看是不是名字不对
            print(">> 当前文档内的对象有: ", [o.Name for o in doc.Objects])

    except Exception as e:
        print(f">> FreeCAD 内部发生异常: {{e}}")
    """

    # --- 3. 自动化执行 ---
    # --- 关键修复：去除缩进 ---
    worker_code = textwrap.dedent(worker_code)

    temp_script = "temp_task.py"
    with open(temp_script, "w", encoding="utf-8") as f:
        f.write(worker_code)

    print(f"call FreeCAD to modify: {os.path.basename(cad_file)} ...")
    print(f"正在调用 FreeCAD 修改文件: {os.path.basename(cad_file)} ...")
    

    try:
        # 优先尝试标准模式
        subprocess.run([fc_cmd, temp_script], check=True)
    except subprocess.CalledProcessError:
        print("\n❌ FreeCAD - error occours check the detail above 运行出错 (请查看上方的详细报错)")
    except PermissionError:
        print("\n⚠️ attempt Shell mode 遇到权限错误，尝试 Shell 模式...")
        subprocess.run(f'"{fc_cmd}" "{temp_script}"', shell=True, check=True)
    except Exception as e:
        print(f"\n❌ error: {e}")
    finally:
        if os.path.exists(temp_script):
            try: os.remove(temp_script) 
            except: pass

    success_message = f"file save in path : {os.path.basename(step_file)}"
    pitch = center2center
    return success_message, pitch














def change_size(cadfile, size_dictonary):
    
    # this change_size function can change any FreeCAD file headless as long as the parameters are associated to the FreeCAD built-in spreadsheet
    # CAD will be also export as STEP under the same path as the "cadfile"

    # size_dictionary = {"length":cube_length, 
    #                     "width":cube_width, 
    #                     "height":cube_height,
    #                     "hole_x":hole_x,
    #                     "hole_y":hole_y,
    #                     "hole_d":hole_d,}
    # !!!!! dictionary keys MUST be identical to the spreadsheet cell Alias !!!!
    

    import subprocess
    import os
    import sys
    import tkinter as tk
    from tkinter import filedialog
    import textwrap  # <--- 新增：用于清除多行字符串的缩进



    # --- 1. 设置路径 ---
    fc_cmd = r"C:\Users\lichengd\AppData\Local\Programs\FreeCAD 1.0\bin\freecadcmd.exe"  # no GUI 
    # fc_cmd = r"C:\Users\lichengd\AppData\Local\Programs\FreeCAD 1.0\bin\freecad.exe"   # with GUI
    
    cad_file = cadfile


    # # -------------- 输出路径和CAD名字 -----------------
    # 1. 获取文件夹路径
    dir_name = os.path.dirname(cad_file)
    # 2. 获取文件名(不带后缀)
    base_name = os.path.splitext(os.path.basename(cad_file))[0]
    # 3. 拼接新路径: 文件夹 + "Export_" + 文件名 + ".step"
    step_file = os.path.join(dir_name, "Export_" + base_name + ".step")


    # ---- table of parameters -----
    # result of Optimization will change the values here

    params_to_update = size_dictonary
    


    # --- path check ---
    if not os.path.exists(fc_cmd):
        print(f"❌ 错误: 找不到 FreeCAD 程序文件: {fc_cmd}")
        sys.exit(1)


    # --- 2. 准备要让 FreeCAD 执行的代码 ---
    # In Python 3.11, you cannot write backslashes inside the curly braces {} of an f-string.
    # Therefore, need to process the path format correctly externally (replace \ with /).
    # 在 Python 3.11 中，不能在 f-string 的 {} 里写反斜杠。
    # 所以需要在外部先处理好路径格式 (把 \ 换成 /)
    cad_file_fixed = cad_file.replace('\\', '/')
    step_file_fixed = step_file.replace('\\', '/')

    # worker—_code will be pass in FreeCAD, and runned by FreeCAD's python console
    #              用来导入进FreeCAD的python终端里，然后再内部运行代码 
    worker_code = f"""
    import FreeCAD
    import Import

    print(">> FreeCAD: start CAD modification...")

    try:
        # 1. Open doc 打开文档
        doc = FreeCAD.openDocument(r"{cad_file_fixed}")
        
        # 2. obtain Spreadsheet   获取 Spreadsheet 对象
        if hasattr(doc, "Spreadsheet"):
            sheet = doc.Spreadsheet
            print(f">> 找到表格Found spreadsheet: {{sheet.Label}} (内部名称 internal ID: {{sheet.Name}})")
            
            # 3. Batch modify model dimension  批量修改参数
            # Dictionary"params" is coming from Main Python 这里的 params 字典是从外部脚本注入进来的
            # Python's f-string will automatically convert the above params_to_update dictionary into a string and inject it here.
            # Python 的 f-string 会自动把上面的 params_to_update 字典转换成字符串形式注入这里
            # such as: {{'channelwidth': 5.0, 'edge2center': 3.0}}
            params = {params_to_update}
            
            for param_name, new_value in params.items():
                print(f">> 正在将 modifiying {{param_name}} 修改为 to {{new_value}} ...")
                # Try to change all params 尝试设置每个参数
                try:
                    sheet.set(param_name, str(new_value))
                except Exception as e:
                    print(f"   ⚠️ Failed to set {{param_name}} ，probaly param_name doesn't exist。error: {{e}}")
            
            # 4. recompute and save 重算并保存
            doc.recompute()
            doc.save()
            print(">> FreeCAD: all modification completed, file saved! 所有修改完成，文件已保存！")
        else:
            print(">> ❌ error: Cannot find the object - 'Spreadsheet' ")

        # 3. export STEP 导出 STEP (独立步骤)
        print("exporting .STEP file")
        output_step = r"{step_file_fixed}"

        body_obj = doc.getObject("Body")
        if body_obj is not None:
            Import.export([body_obj], output_step)
            print(f">> 导出成功 export to: {{output_step}}")
        else:
            print(">> failed: cannot find 'Body'，unable to export >> 失败: 找不到名为 'Body' 的实体，无法导出。")
            # debug: list all name in the doc 调试：列出所有能找到的名字，看看是不是名字不对
            print(">> 当前文档内的对象有 current objectives in the doc: ", [o.Name for o in doc.Objects])

    except Exception as e:
        print(f">> FreeCAD error: {{e}}")
    """

    # --- 3. 自动化执行 ---
    # --- 关键修复：去除缩进 ---
    worker_code = textwrap.dedent(worker_code)

    temp_script = "temp_task.py"
    with open(temp_script, "w", encoding="utf-8") as f:
        f.write(worker_code)

    print(f"call FreeCAD to modify: {os.path.basename(cad_file)} ...")
    print(f"正在调用 FreeCAD 修改文件: {os.path.basename(cad_file)} ...")
    

    try:
        # 优先尝试标准模式
        subprocess.run([fc_cmd, temp_script], check=True)
    except subprocess.CalledProcessError:
        print("\n❌ FreeCAD - error occours check the detail above 运行出错 (请查看上方的详细报错)")
    except PermissionError:
        print("\n⚠️ attempt Shell mode 遇到权限错误，尝试 Shell 模式...")
        subprocess.run(f'"{fc_cmd}" "{temp_script}"', shell=True, check=True)
    except Exception as e:
        print(f"\n❌ error: {e}")
    finally:
        if os.path.exists(temp_script):
            try: os.remove(temp_script) 
            except: pass

    success_message = f"file save in path : {os.path.basename(step_file)}"
  
    return success_message, size_dictonary









if __name__ =="__main__":
    import pprint  # 引入"漂亮打印"模块

    # cad_file = r"C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\Coldplate_spreadsheet.FCStd"
    # channelwidth = 1.6
    # result,pitch = coldplate_size(cad_file, channelwidth)



    cad_file = r"C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\Box_hole_Spreadsheet.FCStd"
    size_dictionary = {"length":20, 
                        "width":50, 
                        "height":20,
                        "hole_x":0,
                        "hole_y":-20,
                        "hole_d":10}
    info,size_dictionary = change_size(cad_file, size_dictionary)
    print(info)
    pprint.pprint(size_dictionary)

    cad_file = r"C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\pin_Spreadsheet.FCStd"
    size_dictionary = {"pin_height":15}

    info,size_dictionary = change_size(cad_file, size_dictionary)
    print(info)
    pprint.pprint(size_dictionary)
    