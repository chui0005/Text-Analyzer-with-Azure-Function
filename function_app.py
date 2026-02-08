# =============================================================================
# IMPORTS - Libraries we need for our function
# =============================================================================
import azure.functions as func  # Azure Functions SDK - required for all Azure Functions
import logging                  # Built-in Python library for printing log messages
import json                     # Built-in Python library for working with JSON data
import re                       # Built-in Python library for Regular Expressions (pattern matching)
from datetime import datetime   # Built-in Python library for working with dates and times
import uuid                     # Built-in Python library for generating unique IDs (not used in this code, but useful for future enhancements) 
import os
from azure.cosmos import CosmosClient, PartitionKey  # Azure Cosmos DB SDK for Python - used to connect to Cosmos DB and handle errors
from azure.core.exceptions import AzureError

# =============================================================================
# COSMOS DB SETUP (reuse across requests)
# =============================================================================
# Expect these in local.settings.json -> Values:
DATABASE_CONNECTION_STRING = os.getenv("DATABASE_CONNECTION_STRING")

# Create client once (good for performance)
_cosmos_client = CosmosClient.from_connection_string(
    DATABASE_CONNECTION_STRING
) if DATABASE_CONNECTION_STRING else None

COSMOS_DATABASE_NAME = os.getenv("COSMOS_DATABASE_NAME")
COSMOS_CONTAINER_NAME = os.getenv("COSMOS_CONTAINER_NAME")

def get_cosmos_container():
    """
    Returns a Cosmos container client.
    Creates the database/container if they don't exist.
    Partition key must match your design: /analysisId
    """
    db = _cosmos_client.create_database_if_not_exists(id=COSMOS_DATABASE_NAME)

    return db.create_container_if_not_exists(
        id=COSMOS_CONTAINER_NAME,
        partition_key=PartitionKey(path="/analysisId")
    )

# =============================================================================
# CREATE THE FUNCTION APP
# =============================================================================
# This creates our Function App with anonymous access (no authentication required)
# Think of this as the "container" that holds all our functions
app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)

# =============================================================================
# DEFINE THE TEXT ANALYZER FUNCTION
# =============================================================================
# The @app.route decorator tells Azure: "When someone visits /api/TextAnalyzer, run this function"
# This is called a "decorator" - it adds extra behavior to our function
@app.route(route="TextAnalyzer")
def TextAnalyzer(req: func.HttpRequest) -> func.HttpResponse:
    """
    This function analyzes text and returns statistics about it.

    Parameters:
        req: The incoming HTTP request (contains the text to analyze)

    Returns:
        func.HttpResponse: JSON response with analysis results
    """

    # Log a message so we can see in Azure Portal when the function is called
    logging.info('Text Analyzer API was called!')

    # =========================================================================
    # STEP 1: GET THE TEXT INPUT
    # =========================================================================
    # First, try to get 'text' from the URL query string
    # Example URL: /api/TextAnalyzer?text=Hello world
    # req.params.get('text') would return "Hello world"
    text = req.params.get('text')

    # If text wasn't in the URL, try to get it from the request body (JSON)
    if not text:
        try:
            # Try to parse the request body as JSON
            # Example body: {"text": "Hello world"}
            req_body = req.get_json()
            text = req_body.get('text')
        except ValueError:
            # If the body isn't valid JSON, just continue (text stays None)
            pass

    # =========================================================================
    # STEP 2: ANALYZE THE TEXT (if text was provided)
    # =========================================================================
    if text:
        # ----- Word Analysis -----
        # split() breaks the text into a list of words
        # "Hello world" becomes ["Hello", "world"]
        words = text.split()

        # len() counts items in a list
        # ["Hello", "world"] has length 2
        word_count = len(words)

        # ----- Character Analysis -----
        # len() on a string counts characters (including spaces)
        # "Hello world" has 11 characters
        char_count = len(text)

        # replace(" ", "") removes all spaces, then we count
        # "Hello world" becomes "Helloworld" (10 characters)
        char_count_no_spaces = len(text.replace(" ", ""))

        # ----- Sentence Analysis -----
        # re.findall() finds all matches of a pattern
        # r'[.!?]+' means: find any sequence of periods, exclamation marks, or question marks
        # "Hello! How are you?" returns ['!', '?'] (2 sentences)
        # The "or 1" means: if no punctuation found, assume at least 1 sentence
        sentence_count = len(re.findall(r'[.!?]+', text)) or 1

        # ----- Paragraph Analysis -----
        # Paragraphs are separated by blank lines (two newlines: \n\n)
        # split('\n\n') breaks text at blank lines
        # We filter out empty paragraphs with "if p.strip()"
        # strip() removes whitespace - empty strings become "" which is False
        paragraph_count = len([p for p in text.split('\n\n') if p.strip()])

        # ----- Reading Time Calculation -----
        # Average reading speed is about 200 words per minute
        # round(x, 1) rounds to 1 decimal place
        # 100 words / 200 wpm = 0.5 minutes
        reading_time_minutes = round(word_count / 200, 1)

        # ----- Average Word Length -----
        # Total characters (no spaces) divided by number of words
        # We check "if word_count > 0" to avoid dividing by zero
        avg_word_length = round(char_count_no_spaces / word_count, 1) if word_count > 0 else 0

        # ----- Find Longest Word -----
        # max() finds the largest item
        # key=len means "compare words by their length"
        # max(["Hi", "Hello", "Hey"], key=len) returns "Hello"
        longest_word = max(words, key=len) if words else ""

        # =====================================================================
        # STEP 3: BUILD THE RESPONSE
        # =====================================================================
        # Create a Python dictionary with all our analysis results
        # This will be converted to JSON format
        analysis_id = str(uuid.uuid4())  # Generate a unique ID for this analysis (useful for tracking)
        response_data = {
            "id": analysis_id, 
            "analysisId": analysis_id,
            "analysis": {
                "wordCount": word_count,
                "characterCount": char_count,
                "characterCountNoSpaces": char_count_no_spaces,
                "sentenceCount": sentence_count,
                "paragraphCount": paragraph_count,
                "averageWordLength": avg_word_length,
                "longestWord": longest_word,
                "readingTimeMinutes": reading_time_minutes
            },
            "metadata": {
                # datetime.utcnow() gets current time, isoformat() converts to string
                # Example: "2024-01-15T14:30:00.000000"
                "analyzedAt": datetime.utcnow().isoformat(),

                # Show first 100 characters of text as a preview
                # The syntax: value_if_true if condition else value_if_false
                # This is called a "ternary operator" or "conditional expression"
                "textPreview": text[:100] + "..." if len(text) > 100 else text
            }
        }

                # =========================================================================
        
        
        # STEP 4: WRITE TO COSMOS DB (upsert)
        # =========================================================================
        try:
            container = get_cosmos_container()
            container.upsert_item(response_data)
        except (AzureError, RuntimeError) as e:
            logging.exception("Failed to write to Cosmos DB")
            return func.HttpResponse(
                json.dumps(
                    {"error": "Failed to store analysis result in Cosmos DB", "details": str(e)},
                    indent=2
                ),
                mimetype="application/json",
                status_code=500
            )
        # =========================================================================
        # STEP 5: RETURN RESPONSE
        # Return a successful HTTP response
        # json.dumps() converts Python dictionary to JSON string
        # indent=2 makes the JSON nicely formatted (2 spaces per indent level)
        # mimetype tells the browser "this is JSON data"
        # status_code=200 means "OK - Success"
        # =========================================================================
        return func.HttpResponse(
            json.dumps(response_data, indent=2),
            mimetype="application/json",
            status_code=200
        )
        
         
    # =========================================================================
    # STEP 6: HANDLE MISSING TEXT (Error Response)
    # =========================================================================
    else:
        # If no text was provided, return helpful instructions
        instructions = {
            "error": "No text provided",
            "howToUse": {
                "option1": "Add ?text=YourText to the URL",
                "option2": "Send a POST request with JSON body: {\"text\": \"Your text here\"}",
                "example": "https://your-function-url/api/TextAnalyzer?text=Hello world"
            }
        }

        # Return an error response
        # status_code=400 means "Bad Request - client made an error"
        return func.HttpResponse(
            json.dumps(instructions, indent=2),
            mimetype="application/json",
            status_code=400
        )
    

# =============================================================================
# NEW FUNCTION: GetAnalysisHistory
# GET /api/GetAnalysisHistory?limit=10
# =============================================================================
@app.route(route="GetAnalysisHistory")
def GetAnalysisHistory(req: func.HttpRequest) -> func.HttpResponse:
    logging.info("GetAnalysisHistory API was called!")

    # Optional limit (default 10, max 200 to avoid huge responses)
    limit_raw = req.params.get("limit", "10")
    try:
        limit = max(1, min(int(limit_raw), 200))
    except ValueError:
        limit = 10

    try:
        container = get_cosmos_container()

        # Cosmos SQL: order by most recent (string ISO timestamps sort correctly)
        query = """
        SELECT * FROM c
        ORDER BY c.metadata.analyzedAt DESC
        """

        items_iter = container.query_items(
            query=query,
            enable_cross_partition_query=True
        )

        results = []
        for i, item in enumerate(items_iter):
            if i >= limit:
                break
            results.append(item)

        payload = {
            "count": len(results),
            "results": results
        }

        return func.HttpResponse(
            json.dumps(payload, indent=2),
            mimetype="application/json",
            status_code=200
        )

    except (AzureError, RuntimeError) as e:
        logging.exception("Failed to retrieve analysis history from Cosmos DB")
        return func.HttpResponse(
            json.dumps(
                {"error": "Failed to retrieve analysis history", "details": str(e)},
                indent=2
            ),
            mimetype="application/json",
            status_code=500
        )