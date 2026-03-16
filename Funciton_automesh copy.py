def automesh(cadfile):
    import os
    import time
    from ansys.meshing import prime
    from ansys.meshing.prime.graphics import PrimePlotter

    start_time = time.perf_counter()

    # ---------------- 启动pyprimemesh --------------------
    prime_client = prime.launch_prime()
    model = prime_client.model
    # Lucid 工具类 (核心)
    mesh_util = prime.lucid.Mesh(model=model)

    # --------- Step 0: Import CAD --------
    print("Step 0: Importing CAD...")
    file_io = prime.FileIO(model=model)
    read_param = prime.ImportCadParams(
        model=model,
        cad_reader_route=prime.CadReaderRoute.WORKBENCH,
        length_unit=prime.LengthUnit.MM
    )
    file_io.import_cad(file_name=cadfile, params=read_param)
    print("CAD file imported successfully.")
    print(f"Detected {len(model.parts)} parts.")

    # --- Step 1: Lucid 自动面网格 (Surface Mesh) ---
    print("\nStep 1: Running Lucid Surface Mesh...")
    
    # Lucid 的 surface_mesh 是一个"黑盒"操作。
    # 它会自动处理尺寸场、曲率和邻近度。
    # 我们给予 0.04 的最小尺寸，让它有能力去捕捉那个"月牙"缝隙。
    try:
        mesh_util.surface_mesh(
            scope=prime.ScopeDefinition(model=model, part_expression="*"),
            min_size=0.04,   # 关键：对应最小特征
            max_size=5.0,
            generate_quads=False # 强制三角面 (为 Tet 做准备)
        )
        print("Lucid Surface Mesh Success.")
    except Exception as e:
        print(f"Lucid Surface Mesh Failed: {e}")
        # 如果这里失败，通常意味着几何拓扑有严重错误，普通网格方法已无解，需用 Wrapper

    # --- Step 2: Lucid 自动体网格 (Volume Mesh) ---
    print("\nStep 2: Running Lucid Volume Mesh (Tet)...")
    
    # 尝试生成四面体网格
    try:
        mesh_util.volume_mesh(
            scope=prime.ScopeDefinition(model=model, part_expression="*"),
            volume_fill_type=prime.VolumeFillType.TET
        )
        print("Lucid Volume Mesh Success.")
    except Exception as e:
        print(f"Lucid Volume Mesh Failed: {e}")
        raise e # 抛出异常让主程序捕获

    # --- Step 3: 创建 Zones ---
    print("Creating Zones from labels...")
    mesh_util.create_zones_from_labels("inlet, outlet")

    # --- Step 4: 导出与检查 ---
    end_time = time.perf_counter()
    total_elapsed_time = end_time - start_time
    print(f"\nTotal Mesh Generation Time: {total_elapsed_time:.2f} seconds")

    # 质量检查
    print("\nChecking mesh quality...")
    search = prime.VolumeSearch(model=model)
    global_scope = prime.ScopeDefinition(model=model, part_expression="*")
    
    # 检查 Skewness
    params_skew = prime.VolumeQualitySummaryParams(
        model=model, scope=global_scope, cell_quality_measures=[prime.CellQualityMeasure.SKEWNESS], quality_limit=[0.90]
    )
    results_skew = search.get_volume_quality_summary(params=params_skew)
    max_skew = 0.0
    if results_skew.quality_results_part:
        max_skew = max([r.max_quality for r in results_skew.quality_results_part])
    print(f"  Global Max Skewness: {max_skew:.4f}")


    # ------- 可视化 --------
    print("\nDisplaying mesh...")
    pl = PrimePlotter(allow_picking=False)
    pl.plot(model)
    pl.show()

    # 导出
    output_folder = r"C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\Fluent_work_dir"
    os.makedirs(output_folder, exist_ok=True)
    output_filename = "Export_Automesh_BoxPin_Lucid.msh"
    save_path = os.path.join(output_folder, output_filename)
    
    mesh_util.write(save_path)
    prime_client.exit()

    return {
        "skewness_max": max_skew,
        "file_path": save_path,
        "generation_time": total_elapsed_time
    }

if __name__ =="__main__":
    cad_file = r'C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\Export_autoAssem_BoxPin.step'
    import os
    if os.path.exists(cad_file):
        try:
            result = automesh(cad_file)
            print("\n" + "="*40)
            print(f"DONE. Exported to: {result['file_path']}")
        except Exception as e:
            print(f"\nCRITICAL ERROR: {e}")
    else:
        print(f"File not found: {cad_file}")