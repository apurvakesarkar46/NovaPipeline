@echo off
REM ============================================================================
REM Setup NovaMart_ETL_DB in MySQL (Windows)
REM Member 3: Adarsh
REM Usage:
REM   set MYSQL_PASSWORD=your_mysql_password
REM   scripts\setup_mysql.bat
REM ============================================================================

if "%MYSQL_HOST%"=="" set MYSQL_HOST=localhost
if "%MYSQL_PORT%"=="" set MYSQL_PORT=3306
if "%MYSQL_USER%"=="" set MYSQL_USER=root

if "%MYSQL_PASSWORD%"=="" (
    set /p MYSQL_PASSWORD=Enter MySQL password for %MYSQL_USER%@%MYSQL_HOST%: 
)

echo Creating NovaMart_ETL_DB and tables...
mysql -h %MYSQL_HOST% -P %MYSQL_PORT% -u %MYSQL_USER% -p%MYSQL_PASSWORD% < sql\01_create_database_and_tables.sql
if %ERRORLEVEL% EQU 0 (
    echo Done! Database NovaMart_ETL_DB is ready.
) else (
    echo ERROR: Failed to initialize NovaMart_ETL_DB. Check MySQL service and credentials.
)
