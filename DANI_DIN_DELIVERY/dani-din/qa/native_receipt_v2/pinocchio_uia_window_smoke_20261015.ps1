# Isolated UI Automation target. No global mouse movement or user app interaction.
$ErrorActionPreference = 'Stop'
$folder = Split-Path -Parent $MyInvocation.MyCommand.Path
$receipt = Join-Path $folder 'פינוקיו_קבלת_UIA_מבודדת.json'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$src = @'
using System;
using System.Drawing;
using System.Windows.Forms;
using System.Windows.Automation;
using System.Threading.Tasks;
public class PinocchioNoActivateForm : Form {
    public int Clicks = 0;
    public PinocchioNoActivateForm() {
        this.Text = "PINOCCHIO_SELFTEST_ONLY";
        this.Name = "PINOCCHIO_QA_SANDBOX";
        this.Size = new Size(235,90);
        this.ShowInTaskbar = false;
        this.FormBorderStyle = FormBorderStyle.FixedToolWindow;
        this.TopMost = false;
        this.Opacity = 0.05;
        Button b = new Button();
        b.Name = "PINOCCHIO_QA_BUTTON";
        b.AccessibleName = "PINOCCHIO_QA_BUTTON";
        b.Text = "PINOCCHIO_QA_BUTTON";
        b.Location = new Point(5,5);
        b.Size = new Size(220,60);
        b.Click += (s,e) => System.Threading.Interlocked.Increment(ref Clicks);
        this.Controls.Add(b);
    }
    protected override bool ShowWithoutActivation { get { return true; } }
    protected override CreateParams CreateParams {
        get {
            CreateParams cp = base.CreateParams;
            cp.ExStyle |= 0x08000000; // WS_EX_NOACTIVATE
            return cp;
        }
    }
}
public static class PinocchioOwnedUIATest {
    public static Task<string> Start(IntPtr windowHandle,int expectedPid) {
        return Task.Run(() => {
            try {
                var root=AutomationElement.FromHandle(windowHandle);
                if (root == null) return "ROOT_MISSING";
                if (root.Current.ProcessId!=expectedPid) return "ROOT_PID_MISMATCH";
                var cond=new PropertyCondition(AutomationElement.NameProperty,"PINOCCHIO_QA_BUTTON");
                var child=root.FindFirst(TreeScope.Descendants,cond);
                if(child==null) return "BUTTON_NOT_FOUND";
                if(child.Current.ProcessId!=expectedPid) return "CHILD_PID_MISMATCH";
                if(!child.Current.IsEnabled) return "DISABLED";
                object pattern;
                if(!child.TryGetCurrentPattern(InvokePattern.Pattern,out pattern)) return "INVOKE_UNSUPPORTED";
                ((InvokePattern)pattern).Invoke();
                return "INVOKE_RETURNED";
            } catch(Exception ex) {
                return "ERROR_"+ex.GetType().Name;
            }
        });
    }
}
'@
Add-Type -TypeDefinition $src -ReferencedAssemblies @('System.Windows.Forms','System.Drawing','UIAutomationClient','UIAutomationTypes')
$form = [PinocchioNoActivateForm]::new()
$area = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
$form.StartPosition = [System.Windows.Forms.FormStartPosition]::Manual
$form.Location = [System.Drawing.Point]::new([math]::Max(0,$area.Right-240),[math]::Max(0,$area.Bottom-96))
$cursorBefore = [System.Windows.Forms.Cursor]::Position
$outcome = 'NOT_RUN'
try {
    $form.Show()
    [System.Windows.Forms.Application]::DoEvents()
    $pidCurrent=[System.Diagnostics.Process]::GetCurrentProcess().Id
    $task = [PinocchioOwnedUIATest]::Start($form.Handle,$pidCurrent)
    $stop = [System.Diagnostics.Stopwatch]::StartNew()
    while(-not $task.IsCompleted -and $stop.Elapsed.TotalSeconds -lt 8) {
        [System.Windows.Forms.Application]::DoEvents()
        [System.Threading.Thread]::Sleep(30)
    }
    if(-not $task.IsCompleted) {
        $outcome='TIMEOUT'
    } else {
        $outcome=$task.Result
        [System.Windows.Forms.Application]::DoEvents()
    }
    $clicked = $form.Clicks
} finally {
    $form.Close()
    $form.Dispose()
}
$cursorAfter = [System.Windows.Forms.Cursor]::Position
$pass = ($outcome -eq 'INVOKE_RETURNED' -and $clicked -eq 1)
$report=[ordered]@{
    timestamp=(Get-Date).ToString('o')
    device=$env:COMPUTERNAME
    tested_window='PINOCCHIO_SELFTEST_ONLY'
    target_scope='OWN_PROCESS_ONLY'
    input_path='Windows UIAutomation InvokePattern'
    native_ui_action=$outcome
    actual_button_click_count=$clicked
    exactly_one_activation=($clicked -eq 1)
    physical_mouse_api_invoked=$false
    cursor_observed_same=($cursorBefore -eq $cursorAfter)
    personal_app_or_browser_targeted=$false
    live_engine_or_database_changed=$false
    qa_pass=$pass
}
$report | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $receipt -Encoding UTF8
$again=Get-Content -LiteralPath $receipt -Encoding UTF8 -Raw | ConvertFrom-Json
if($again.qa_pass -ne $pass -or $again.actual_button_click_count -ne $clicked){throw 'QA receipt readback mismatch'}
Write-Output ('PINOCCHIO_UIA_QA='+($report|ConvertTo-Json -Compress))
if(-not $pass){exit 2}
