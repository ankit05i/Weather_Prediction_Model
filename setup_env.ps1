# Creates a venv and installs dependencies listed in requirements.txt
# Run in PowerShell from the project root: .\setup_env.ps1

Write-Host "Creating virtual environment in .venv..."
python -m venv .venv

Write-Host "Activating virtual environment in current shell..."
. .\venv\Scripts\Activate.ps1

Write-Host "Upgrading pip and installing dependencies from requirements.txt..."
python -m pip install --upgrade pip
pip install -r requirements.txt

Write-Host "Done. Activate the venv with: .\\venv\\Scripts\\Activate.ps1"
