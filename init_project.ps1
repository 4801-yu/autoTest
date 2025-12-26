# ===============================
# Project Structure Initializer
# ===============================

$dirs = @(
  # config
  "config",

  # tests
  "tests",
  "tests/pages",
  "tests/fixtures",

  # utils
  "utils",
  "utils/browser",
  "utils/element",
  "utils/crud",
  "utils/data",
  "utils/ui",
  "utils/api",

  # data
  "data",
  "data/test_data",
  "data/test_data/create_data",
  "data/test_data/query_data",
  "data/test_data/export_data",
  "data/fixtures",
  "data/schemas",

  # reports
  "reports",
  "reports/html_reports",
  "reports/json_reports",
  "reports/screenshots",

  # logs
  "logs",
  "logs/test_logs",
  "logs/error_logs",

  # scripts
  "scripts"
)

# Create directories
$dirs | ForEach-Object {
  New-Item -ItemType Directory -Path $_ -Force | Out-Null
}

# __init__.py files (Python packages)
$initDirs = @(
  "config",
  "tests",
  "tests/pages",
  "tests/fixtures",
  "utils",
  "utils/browser",
  "utils/element",
  "utils/crud",
  "utils/data",
  "utils/ui",
  "utils/api",
  "data"
)

$initDirs | ForEach-Object {
  $file = Join-Path $_ "__init__.py"
  if (-not (Test-Path $file)) {
    New-Item -ItemType File -Path $file | Out-Null
  }
}

# Core files
$files = @(
  # config
  "config/settings.py",
  "config/test_config.py",
  "config/element_config.py",
  "config/data_config.py",

  # tests
  "tests/conftest.py",
  "tests/test_base.py",
  "tests/test_save.py",
  "tests/test_crud.py",
  "tests/test_query.py",
  "tests/test_export.py",

  # pages
  "tests/pages/base_page.py",
  "tests/pages/login_page.py",

  # fixtures
  "tests/fixtures/data_fixtures.py",
  "tests/fixtures/browser_fixtures.py",

  # utils - browser
  "utils/browser/browser_manager.py",
  "utils/browser/driver_helper.py",

  # utils - element
  "utils/element/element_finder.py",
  "utils/element/element_actions.py",
  "utils/element/wait_strategies.py",

  # utils - crud
  "utils/crud/base_tester.py",
  "utils/crud/create_tester.py",
  "utils/crud/read_tester.py",
  "utils/crud/update_tester.py",
  "utils/crud/delete_tester.py",
  "utils/crud/form_handler.py",
  "utils/crud/data_generator.py",
  "utils/crud/validator.py",

  # utils - data
  "utils/data/data_loader.py",
  "utils/data/data_generator.py",
  "utils/data/data_validator.py",

  # utils - ui
  "utils/ui/form_utils.py",
  "utils/ui/table_utils.py",
  "utils/ui/dialog_utils.py",

  # utils - api
  "utils/api/api_client.py",
  "utils/api/api_validator.py",

  # utils root
  "utils/logger.py",
  "utils/decorators.py",
  "utils/helpers.py",
  "utils/constants.py",

  # scripts
  "scripts/run_tests.py",
  "scripts/setup_env.py",
  "scripts/generate_data.py",

  # root files
  "requirements.txt",
  "pytest.ini",
  ".env.example",
  "README.md",
  ".gitignore"
)

$files | ForEach-Object {
  if (-not (Test-Path $_)) {
    New-Item -ItemType File -Path $_ | Out-Null
  }
}

Write-Host "Project structure created successfully."
