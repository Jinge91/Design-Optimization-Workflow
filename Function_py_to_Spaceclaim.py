# note 
" 1. record the Extract Volume and Share Topolopy in SpaceClaim and save these operation as SpaceClaim codes(.scscript)"
" 2. use this launch command to launch the SpaceClaim and run the code to Open CAD and do the processing"
" 3. after adding flow volume and share topology, save as .scdoc file, Not .step file, otherwise shared topology will lose"

def autoVolumeShare():
    import os
    import sys   
    import subprocess
    from pathlib import Path

    # C:\Program Files\ANSYS Inc\v252\scdm\SpaceClaim.exe 
    SPACECLAIM_EXE = Path(r"C:\Program Files\ANSYS Inc\v252\scdm\SpaceClaim.exe")
    SCRIPT_FILE    = Path(r"C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\Python_to_Ansys\autoVolumeShare_forAutoAssem.scscript")
    # CAD_FILE       = Path(r"C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\Python_to_Ansys\ColdPlate_2_1d0203mmWidth_MaxRuner.STEP")
    CAD_FILE       = Path(r"C:\Users\lichengd\OneDrive - Oregon State University\1. PhD\Chiller\automation\Chiller_auto_Python\CAD_files\Export_autoAssem_coldplate.step")

    cmd = [
        str(SPACECLAIM_EXE),
        "/Headless=True",                 # True → no GUI; False → watch it run
        "/Splash=False",                   # hides splash screen
        f"/RunScript={SCRIPT_FILE}",
        f"/ScriptArgs={CAD_FILE}",       # omit if the scscript needs no args
        "/ExitAfterScript=True"            # SpaceClaim closes when done
        # Optionally: '/ScriptAPI=23'      # lock API version if you need to
    ]

    subprocess.run(cmd, check=True, shell=True)

    success_message = f"Post CAD processing completed - fluid volume created and topology shared "

    return success_message

if __name__ =="__main__":
    result = autoVolumeShare()
    print(result)