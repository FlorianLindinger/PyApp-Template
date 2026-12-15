# Invoked only by the disposable guest runner on its signed-in desktop.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing,UIAutomationClient,UIAutomationTypes
$element = [System.Windows.Automation.AutomationElement]
$scope = [System.Windows.Automation.TreeScope]
$window = [IntPtr][long]$env:PROBE_WINDOW
$action = $env:PROBE_ACTION

if ($window -ne [IntPtr]::Zero) {
    $target = $element::FromHandle($window)
    if ($target.Current.Name -ne 'PyApp-Template') { throw 'Unexpected UI Automation window' }
    if ($action -in 'prevent','ask') {
        # IDOK or IDNO, independent of the guest's Windows display language.
        $id = if ($action -eq 'prevent') { '1' } else { '7' }
        $button = $target.FindFirst($scope::Descendants, [System.Windows.Automation.PropertyCondition]::new($element::AutomationIdProperty, $id))
        if (!$button) { throw 'Missing instance policy button' }
    }
    if ($action -eq 'example') {
        $shell = New-Object -ComObject Shell.Application
        $link = $shell.Namespace($env:PROBE_PROJECT).ParseName('PyApp-Template (No-Terminal).lnk')
        $identity = $link.ExtendedProperty('System.AppUserModel.ID')
        if ($identity -notmatch '^pyapp-template\.[0-9a-f]{10}W$') { throw 'Unexpected taskbar identity' }
        Write-Output "Taskbar identity $identity"
    }
}
if ($action -eq 'browser') {
    $browser = Get-Process msedge,chrome,firefox -ErrorAction SilentlyContinue |
        Where-Object { $_.MainWindowTitle -like '*PyApp-Template*' } | Select-Object -First 1
    if (!$browser) { throw 'The browser terminal tab is missing' }
    $target = $element::FromHandle($browser.MainWindowHandle)
    $target.SetFocus()
    Start-Sleep -Milliseconds 500
}
if ($action -eq 'jump-list') {
    $bar = $element::FromHandle([IntPtr][long]$env:PROBE_TASKBAR)
    $buttons = $bar.FindAll($scope::Descendants, [System.Windows.Automation.PropertyCondition]::new($element::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button))
    $app = $buttons | Where-Object { $_.Current.Name -like '*PyApp-Template*' } | Select-Object -First 1
    if ($app -and $app.Current.IsKeyboardFocusable) {
        $app.SetFocus()
        if ($app.Current.HasKeyboardFocus) {
            [System.Windows.Forms.SendKeys]::SendWait('+{F10}')
            Start-Sleep -Milliseconds 900
            $task = $element::RootElement.FindFirst($scope::Descendants, [System.Windows.Automation.PropertyCondition]::new($element::NameProperty, 'Always on top (on/off)'))
            Write-Output "Jump list action visible to UI Automation $([bool]$task)"
            $closeMenu = $true
        }
    }
    if (!$closeMenu) { Write-Output 'Taskbar button inaccessible to UI Automation. Review manually.' }
}
if ($action -eq 'notification') {
    $toast = $element::RootElement.FindFirst($scope::Descendants, [System.Windows.Automation.PropertyCondition]::new($element::NameProperty, 'PyApp desktop probe'))
    Write-Output "Notification visible to UI Automation $([bool]$toast)"
}
$screen = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$bitmap = [System.Drawing.Bitmap]::new($screen.Width, $screen.Height)
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
try {
    $graphics.CopyFromScreen($screen.Location, [System.Drawing.Point]::Empty, $screen.Size)
    $bitmap.Save($env:PROBE_IMAGE, [System.Drawing.Imaging.ImageFormat]::Png)
} finally {
    $graphics.Dispose()
    $bitmap.Dispose()
}
if ($closeMenu) { [System.Windows.Forms.SendKeys]::SendWait('{ESC}') }
if ($button) {
    $button.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
}
if ($action -eq 'browser') {
    if ($element::FocusedElement.Current.ProcessId -ne $browser.Id -and
        (Get-Process -Id $element::FocusedElement.Current.ProcessId).ProcessName -ne $browser.ProcessName) {
        throw 'Browser terminal lost focus'
    }
    [System.Windows.Forms.SendKeys]::SendWait('4826{ENTER}')
}
