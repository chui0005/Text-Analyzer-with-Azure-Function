# Text Analyzer Azure Function

## Overview

This project is an Azure Functions Python app that analyzes text input, 
stores analysis results in Azure Cosmos DB, and provides an API endpoint 
to retrieve analysis history.

## Prerequisites

- Python 3.9+
- Azure Functions Core Tools
- Virtual environment support (venv)
- Azure Cosmos DB account configured
- (Optional) Azure Storage account OR Azurite for local function 
- runtime

## Local Setup Instructions

1. Clone the project

git clone https://github.com/chui0005/26W_CST8917_Lab1.git
cd MyFunctionProject


2. Create and activate virtual environment

Mac/Linux:

python -m venv .venv
source .venv/bin/activate


Windows PowerShell:

python -m venv .venv
.\.venv\Scripts\Activate.ps1


3. Install dependencies

pip install -r requirements.txt


If needed:

pip install azure-cosmos azure-functions


## Environment Variables (local.settings.json)

Create or update:
```
{
  "IsEncrypted": false,
  "Values": {
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "AzureWebJobsStorage": "UseDevelopmentStorage=true",
    "DATABASE_CONNECTION_STRING": "<cosmos-connection-string>",
    "COSMOS_DATABASE_NAME": "<analysis-db>",
    "COSMOS_CONTAINER_NAME": "<results>"
  }
}
```

### Required values

- DATABASE_CONNECTION_STRING
    - Cosmos DB connection string from Azure Portal.
- COSMOS_DATABASE_NAME
    - Database storing analysis results.
- COSMOS_CONTAINER_NAME
    - Container with partition key /analysisId.
- AzureWebJobsStorage
    - Either:
        - UseDevelopmentStorage=true (Azurite), OR
        - Real Azure Storage connection string.

## Run Locally

Start the Azure Functions runtime:
```
func start
```

Function endpoints:

Analyze Text
```
POST http://localhost:7071/api/TextAnalyzer
```
Example body:
```
{
  "text": "Serverless computing is amazing."
}
```

Get Analysis History
```
GET http://localhost:7071/api/GetAnalysisHistory?limit=10
```
## Notes

- local.settings.json should NOT be committed to source control.
- Cosmos DB must exist before running locally unless your code 
- auto-creates it.
- Ensure the container partition key is /analysisId.

## Deployment

When deploying to Azure:

- Move environment variables to: Azure Function App → Settings → Enviroment variable →  Application Settings
- Do NOT use Azurite in production.
