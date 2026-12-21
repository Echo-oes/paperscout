@echo off
chcp 936 >nul
cd /d "%~dp0"
title PaperScout 智能文献调研助手
color 0A

:menu
cls
echo.
echo  ============================================================
echo.
echo            PaperScout  智能文献调研助手
echo.
echo  ============================================================
echo.
echo    [1] 快速演示    —— 自动调研一个示例主题（推荐先试这个）
echo.
echo    [2] 自己输入主题 —— 输入你想查的主题
echo.
echo    [3] 查看历史调研记录
echo.
echo    [4] 运行评估实验（约几分钟）
echo.
echo    [5] 打开生成的报告文件夹
echo.
echo    [0] 退出
echo.
echo  ------------------------------------------------------------
set /p choice=   请输入选项数字，然后按回车：

if "%choice%"=="1" goto demo
if "%choice%"=="2" goto custom
if "%choice%"=="3" goto history
if "%choice%"=="4" goto eval
if "%choice%"=="5" goto reports
if "%choice%"=="0" goto end
echo   输入无效，请重新输入。
timeout /t 2 >nul
goto menu

:demo
cls
echo  【快速演示】正在调研示例主题，请稍候（需联网，约 10-30 秒）
echo  主题：大语言模型智能体的记忆机制研究
echo.
python main.py --topic "大语言模型智能体的记忆机制研究" --chat
echo.
echo  演示结束。想继续追问就在上面输入问题，输入 exit 退出追问。
echo.
pause
goto menu

:custom
cls
set /p topic=  请输入你想调研的主题（例如：图神经网络在推荐系统中的应用）：
echo.
echo  正在调研："%topic%" ，请稍候（需联网，约 10-30 秒）
echo.
python main.py --topic "%topic%" --chat
echo.
echo  调研结束。想继续追问就输入问题，输入 exit 退出追问。
echo.
pause
goto menu

:history
cls
echo  ===== 历史调研记录 =====
echo.
python main.py --list-sessions
echo.
echo  提示：想追问某次调研，记下它前面的会话ID，回到菜单选 [2] 重新调研，
echo        或在项目目录里手动运行：python main.py --followup "你的问题" --session 会话ID
echo.
pause
goto menu

:eval
cls
echo  【评估实验】正在运行 12 条测试用例，请稍候（约几分钟）
echo.
python main.py --eval
echo.
echo  评估结束，结果已保存到 evaluation\results 文件夹。
echo.
pause
goto menu

:reports
start "" "%~dp0reports"
goto menu

:end
exit
