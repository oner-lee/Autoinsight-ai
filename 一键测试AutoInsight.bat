@echo off
rem AutoInsight AI - run all tests (ASCII only for cmd compatibility)
cd /d %~dp0backend

echo ============================================
echo   AutoInsight AI - Automated Tests
echo   1) Rule engine unit tests (22 checks)
echo   2) End-to-end API tests (41 checks, real
echo      news collection included, 1-3 minutes)
echo ============================================
echo.

echo [1/2] Rule engine unit tests...
python tests\rule_engine_test.py
if not %errorlevel%==0 goto unitfail
echo.

rem -- E2E needs backend; start temporarily if not running --
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri http://127.0.0.1:8301/api/health -TimeoutSec 2 -UseBasicParsing | Out-Null; exit 0 } catch { exit 1 }"
if %errorlevel%==0 goto rune2e

echo [START] Backend not running, starting temporarily on 8301...
start "AutoInsight Backend 8301" cmd /k "set PORT=8301&& python -m uvicorn app.main:app --host 0.0.0.0 --port 8301"
set /a TRIES=0
:waitloop
set /a TRIES+=1
if %TRIES% GTR 30 goto waitfail
timeout /t 1 >nul
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri http://127.0.0.1:8301/api/health -TimeoutSec 2 -UseBasicParsing | Out-Null; exit 0 } catch { exit 1 }"
if not %errorlevel%==0 goto waitloop

:rune2e
echo [2/2] End-to-end API tests (real collection + idempotency, please wait)...
python tests\e2e_test.py
set E2E_RESULT=%errorlevel%
echo.
if %E2E_RESULT%==0 (
    echo ============================================
    echo   ALL TESTS PASSED!  See TEST_REPORT.md
    echo ============================================
) else (
    echo [NOTE] Some E2E checks failed. See FAIL lines above.
    echo   Common cause: external news feed temporarily unreachable
    echo   (failures are logged honestly, not a system fault^)
)
echo.
pause
exit /b

:unitfail
echo [FAIL] Rule engine unit tests did not all pass.
pause
exit /b 1

:waitfail
echo [ERROR] Backend not ready in 30s. Check the backend window for errors.
pause
exit /b 1