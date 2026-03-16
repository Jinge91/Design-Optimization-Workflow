
    # This is the one that generate good quality mesh for Fluent and has wall + wall shodows in Fluent(for heat transfer)

    # Total Mesh Generation Time: 103.15 seconds

    # Checking mesh quality...
    #   Checking Skewness (0=best, >0.9=bad)...
    #     Maximum Skewness: 0.7999 (Target < 0.9)
    #     Cells exceeding 0.90 skewness: 0

    #   Checking Inverse Orthogonal (0=best, >0.9=bad)...
    #     Maximum Inverse Orthogonal: 0.7999 (Target < 0.9)
    #     Cells exceeding 0.90 Inverse Orthogonal: 0

    #   Checking Aspect Ratio (1=best, >50=bad for GPU)...
    #     Maximum Aspect Ratio: 16.47 (Target < 50 for GPU)
    #     Cells exceeding 50.0 aspect ratio: 0





def automesh(cadfile):
    import os
    import tempfile
    import time
    import traceback

    from ansys.meshing import prime
    from ansys.meshing.prime.graphics import PrimePlotter

    start_time = time.perf_counter()

    # ---------------- 启动pyprimemesh --------------------
    
    prime_client = prime.launch_prime()
    try:
        model = prime_client.model
        mesh_util = prime.lucid.Mesh(model=model)

        
        # coldplate = r'C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\Python_to_Mesh\autoVolume_ColdPlate_2_1d0203mmWidth_MaxRuner.scdocx'
        # coldplate = r'C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\Test_Auto_assem_coldplate.scdocx'
        # coldplate = r'C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\Test_SC_assem_coldplate.scdocx'
        # coldplate = r'C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\Export_Coldplate_spreadsheet.step'
        coldplate = cadfile

        # --------- Step 0: Import CAD with WORKBENCH route --------
        print("Step 0: Importing CAD with WORKBENCH route...")
        file_io = prime.FileIO(model=model)
        read_param = prime.ImportCadParams(
            model=model,
            cad_reader_route=prime.CadReaderRoute.WORKBENCH
        )
        file_io.import_cad(file_name=coldplate, params=read_param)
        print("CAD file import successfully.")

        # 获取部件列表
        all_parts = model._parts 
        print("\n--- Inspecting Parts for CHT ---")
        for part in all_parts:
            print(f"  - Part ID: {part.id}, Name: '{part.name}'")

        # --- Step 1: 设置尺寸控制 (PROXIMITY 策略) ---
        print("\nStep 1: Setting Global and PROXIMITY Size Controls...")

        # 1a. 设置全局尺寸 (min=0.04 消除冲突，并修复 Aspect Ratio)
        global_sizing_params = prime.GlobalSizingParams(
            model=model, min=0.04, max=1.0, growth_rate=1.2 # Max size 设为 1.0mm 避免过度加密
        )
        model.set_global_sizing_params(params=global_sizing_params)

        # 1b. 全局曲率 (关闭)
        curve_control = model.control_data.create_size_control(prime.SizingType.CURVATURE)
        curve_params = prime.CurvatureSizingParams(model=model, min=0.04, max=1.0, normal_angle=180.0) # 180 = OFF
        curve_control.set_curvature_sizing_params(curve_params)
        curve_control.set_scope(prime.ScopeDefinition(
            model=model, part_expression="*", entity_type=prime.ScopeEntity.FACEANDEDGEZONELETS 
        ))
        curve_control.set_suggested_name("global_curvature_control")

        # 1c. 关键修复：添加“邻近度”控制 (自动处理所有 0.125mm 的薄壁)
        print("  Adding Proximity control (Elements per Gap = 3)...")
        prox_control = model.control_data.create_size_control(prime.SizingType.PROXIMITY)
        prox_params = prime.ProximitySizingParams(
            model=model,
            elements_per_gap=3, # <--- 关键：强制在 0.125mm 间隙中放 3 个单元
            min=0.04,           
            max=1.0,
            growth_rate=1.2
        )
        prox_control.set_proximity_sizing_params(prox_params)
        prox_control.set_scope(prime.ScopeDefinition(
            model=model, part_expression="*", entity_type=prime.ScopeEntity.FACEANDEDGEZONELETS # <--- 最稳健的类型
        ))
        prox_control.set_suggested_name("global_proximity_control")


        # --- Step 2: 计算尺寸场并生成共形表面网格 ---
        print("\nStep 2: Computing Size Field & Generating Conformal Surface Mesh...")

        # 2a. 计算尺寸场 (合并全局曲率和邻近度)
        size_field = prime.SizeField(model=model)
        all_control_ids = [curve_control.id, prox_control.id] # <--- 关键：只使用 Curvature 和 Proximity
        size_field_res = size_field.compute_volumetric(
            size_control_ids=all_control_ids,
            volumetric_sizefield_params=prime.VolumetricSizeFieldComputeParams(model=model)
        )

        # 2b. 生成表面网格 (Standard API)
        surfer = prime.Surfer(model)
        conformal_tri_params = prime.SurferParams(
            model=model,
            generate_quads=False, # 全三角，保证共形
            size_field_type=prime.SizeFieldType.VOLUMETRIC # 告诉 Surfer 使用我们计算的尺寸场
        )

        for part in all_parts:
            topo_faces = part.get_topo_faces()
            if not topo_faces: continue
            print(f"    Applying CONFORMAL TRI mesh to Part ID: {part.id}")
            
            surfer.mesh_topo_faces(
                part_id=part.id, 
                topo_faces=topo_faces, 
                params=conformal_tri_params 
            )
        print("Step 2 Completed.")

        # --- Step 3: Volume Mesh (纯 Poly，无边界层测试) ---
        print("\nStep 3: Generating Volume Mesh (Pure Poly, No Prisms Test)...")

        # 3a. 创建 Zones (用于 Fluent 识别边界)
        mesh_util.create_zones_from_labels("inlet, outlet") 

        # 3b. 定义体积网格参数 (纯 Poly)
        automesh_params_poly = prime.AutoMeshParams(
            model=model,
            volume_fill_type=prime.VolumeFillType.POLY
            # 暂时不加边界层，确保核心网格质量
        )

        # 3c. 执行体积网格划分
        auto_mesher = prime.AutoMesh(model)
        for part in all_parts:
            # 对所有部件应用统一的纯 Poly 策略
            results = auto_mesher.mesh(part_id=part.id, automesh_params=automesh_params_poly)
            if results.error_code != prime.ErrorCode.NOERROR:
                print(f"      WARNING: Volume meshing failed for part ID {part.id} with error {results.error_code}")

        end_time = time.perf_counter()
        total_elapsed_time = end_time- start_time
        print(f"\nTotal Mesh Generation Time: {total_elapsed_time:.2f} seconds")


        ############################################################################
        # --- 第 4 步：检查网格质量 (已修正并扩展) ---
        print("\nChecking mesh quality...")

        # 4a. 初始化一个体积搜索工具 (只需要一次)
        search = prime.VolumeSearch(model=model)
        global_scope = prime.ScopeDefinition(model=model, part_expression="*")

        # ---------------------------------------------------
        # 检查 1：歪斜度 (Skewness)
        # ---------------------------------------------------
        print("  Checking Skewness (0=best, >0.9=bad)...")
        params_skew = prime.VolumeQualitySummaryParams(
            model=model,
            scope=global_scope, 
            cell_quality_measures=[prime.CellQualityMeasure.SKEWNESS], # (API 验证正确)
            quality_limit=[0.90] # 检查 > 0.9 的单元
        )
        results_skew = search.get_volume_quality_summary(params=params_skew)

        global_max_skewness = 0.0
        total_bad_cells_skew = 0
        if not results_skew.quality_results_part:
            print("    Error: No Skewness results found.")
        else:
            for part_result in results_skew.quality_results_part:
                # 歪斜度：我们关心“最大值”(越接近1越差)
                if part_result.max_quality > global_max_skewness:
                    global_max_skewness = part_result.max_quality
                total_bad_cells_skew += part_result.n_found
                
        print(f"    Maximum Skewness: {global_max_skewness:.4f} (Target < 0.9)")
        print(f"    Cells exceeding 0.90 skewness: {total_bad_cells_skew}")

        # ---------------------------------------------------
        # 检查 2：反向正交质量 (Inverse Orthogonal)
        # ---------------------------------------------------
        # (OQ > 0.1 约等于 IO < 0.9)
        print("\n  Checking Inverse Orthogonal (0=best, >0.9=bad)...") 
        params_io = prime.VolumeQualitySummaryParams(
            model=model,
            scope=global_scope, 
            # 关键修复：使用 INVERSEORTHOGONAL
            cell_quality_measures=[prime.CellQualityMeasure.INVERSEORTHOGONAL], 
            quality_limit=[0.9] # 检查 > 0.9 的单元
        )
        results_io = search.get_volume_quality_summary(params=params_io)

        global_max_io = 0.0
        total_bad_cells_io = 0
        if not results_io.quality_results_part:
            print("    Error: No Inverse Orthogonal results found.")
        else:
            for part_result in results_io.quality_results_part:
                # 反向正交质量：我们关心“最大值”(越接近1越差)
                if part_result.max_quality > global_max_io:
                    global_max_io = part_result.max_quality
                total_bad_cells_io += part_result.n_found

        print(f"    Maximum Inverse Orthogonal: {global_max_io:.4f} (Target < 0.9)")
        print(f"    Cells exceeding 0.90 Inverse Orthogonal: {total_bad_cells_io}")

        # ---------------------------------------------------
        # 检查 3：横纵比 (Aspect Ratio)
        # ---------------------------------------------------
        print("\n  Checking Aspect Ratio (1=best, >50=bad for GPU)...")
        params_ar = prime.VolumeQualitySummaryParams(
            model=model,
            scope=global_scope, 
            # 关键修复：使用 ASPECTRATIO
            cell_quality_measures=[prime.CellQualityMeasure.ASPECTRATIO], 
            quality_limit=[50.0] # 检查 > 50 的单元
        )
        results_ar = search.get_volume_quality_summary(params=params_ar)

        global_max_ar = 0.0
        total_bad_cells_ar = 0
        if not results_ar.quality_results_part:
            print("    Error: No Aspect Ratio results found.")
        else:
            for part_result in results_ar.quality_results_part:
                # 横纵比：我们关心“最大值”(越高越差)
                if part_result.max_quality > global_max_ar:
                    global_max_ar = part_result.max_quality
                total_bad_cells_ar += part_result.n_found

        print(f"    Maximum Aspect Ratio: {global_max_ar:.2f} (Target < 50 for GPU)")
        print(f"    Cells exceeding 50.0 aspect ratio: {total_bad_cells_ar}")

        # -------------------------- 检查结束 ---------------------------------------



        # --- --------------------第 5 步：可视化和导出 --------------------------
        # print('print model details')
        # print(model)
        # print("\nDisplaying mesh...")
        # pl = PrimePlotter(allow_picking=False)
        # pl.plot(model)
        # pl.show()

        # =========================== (导出代码保持不变) =========================
        print("exporting mesh file ......")
        output_folder = r"C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\Fluent_work_dir\Meshsurface_case"
        output_filename = "Export_Automesh_coldplate_proximity.msh" 
        os.makedirs(output_folder, exist_ok=True)
        save_path = os.path.join(output_folder, output_filename)

        mesh_util.write(save_path) 
        assert os.path.exists(save_path)
        print(f"Mesh file successfully exported to {output_folder}.")


        # === 修改开始：打包数据 ===
        # 将所有关键信息放入一个字典中
        mesh_stats = {
            "skewness_max": global_max_skewness,
            "skewness_bad_count": total_bad_cells_skew,
            "io_max": global_max_io,
            "io_bad_count": total_bad_cells_io,
            "ar_max": global_max_ar,
            "ar_bad_count": total_bad_cells_ar,
            "file_path": save_path,
            "generation_time": total_elapsed_time
        }

        return mesh_stats

      # ======================= shutdone ============================
    except Exception as e:
        print(f"\n" + "!"*60)
        print(f"🚨 [CRITICAL ERROR] PrimeMesh 发生崩溃！完整报错追踪如下：")
        traceback.print_exc()  # <--- 这句会打印出红色的完整报错行号和原因
        print("!"*60 + "\n")
        return None

    finally:
        # === 最小改动：确保 100% 退出，并增加缓冲时间 ===
        print("Closing Prime client and waiting for resources to clear...")
        prime_client.exit()
        time.sleep(3)  # <--- 你建议的延时，给电脑 3 秒钟回收内存和端口







if __name__ =="__main__":
    cad = r'C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\Export_autoVolumeShare_coldplate.scdocx'
    result_data = automesh(cad)
    

    # 2. 格式化打印总结报告
    print("\n" + "="*40)
    print("      MESH GENERATION REPORT      ")
    print("="*40)

    print(f"Time to generate mesh")
    print(f" {result_data['generation_time']:.2f} seconds")
    
    print(f"1. Skewness Quality:")
    print(f"   - Maximum Skewness: {result_data['skewness_max']:.4f} (Target < 0.9)")
    print(f"   - Bad Cells (>0.9): {result_data['skewness_bad_count']}")
    
    print(f"\n2. Inverse Orthogonal Quality:")
    print(f"   - Maximum I.O.:     {result_data['io_max']:.4f} (Target < 0.9)")
    print(f"   - Bad Cells (>0.9): {result_data['io_bad_count']}")
    
    print(f"\n3. Aspect Ratio:")
    print(f"   - Maximum A.R.:     {result_data['ar_max']:.2f} (Target < 50)")
    print(f"   - Bad Cells (>50):  {result_data['ar_bad_count']}")
    
    print("-" * 40)
    print(f"📂 Export Location:\n{result_data['file_path']}")
    print("=" * 40)

    