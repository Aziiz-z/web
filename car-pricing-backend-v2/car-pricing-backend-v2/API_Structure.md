# API Structure – Car Pricing Backend

## Base URL

```
Development:  http://localhost:5000
Production:   https://your-app.onrender.com
```

## Response Format

Every endpoint returns this unified structure:

```json
// Success
{
  "success": true,
  "data": { ... },
  "error": null
}

// Error
{
  "success": false,
  "data": null,
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable message",
    "details": null
  }
}
```

---

## Endpoints

### 1. Health Check

| | |
|---|---|
| **Method** | `GET` |
| **Path** | `/` |
| **Description** | Check if the API is running |

**Response:**
```json
{
  "success": true,
  "data": { "status": "running", "service": "car-pricing-api" },
  "error": null
}
```

---

### 2. Predict Price

| | |
|---|---|
| **Method** | `POST` |
| **Path** | `/predict` |
| **Content-Type** | `application/json` |
| **Description** | Submit car details, receive price prediction |

**Request Body:**
```json
{
  "Make": "Toyota",
  "Type": "Camry",
  "Year": 2019,
  "Origin": "Saudi",
  "Color": "White",
  "Options": "Full",
  "Engine_Size": 2.5,
  "Fuel_Type": "Gas",
  "Gear_Type": "Automatic",
  "Mileage": 50000,
  "Region": "Riyadh"
}
```

**Fields:**

| Field | Type | Required | Constraints |
|-------|------|----------|-------------|
| Make | string | Yes | Non-empty |
| Type | string | Yes | Non-empty |
| Year | integer | Yes | 2005 – current year + 1 |
| Origin | string | Yes | Non-empty |
| Color | string | Yes | Non-empty |
| Options | string | Yes | Non-empty |
| Engine_Size | float | Yes | 0.5 – 8.0 |
| Fuel_Type | string | Yes | Non-empty |
| Gear_Type | string | Yes | Non-empty |
| Mileage | integer | Yes | 0 – 500,000 |
| Region | string | Yes | Non-empty |

**Success Response (200):**
```json
{
  "success": true,
  "data": {
    "predicted_price": 65000.0,
    "ci90_lower": 54750.0,
    "ci90_upper": 75250.0,
    "segment": "Mid-Range",
    "model_name": "LightGBM",
    "car_age": 7,
    "history_id": 1
  },
  "error": null
}
```

**Error Response (400) – Validation:**
```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Year: Value error, Year must be between 2005 and 2027",
    "details": [...]
  }
}
```

---

### 3. Get History

| | |
|---|---|
| **Method** | `GET` |
| **Path** | `/history` |
| **Description** | Retrieve past predictions with pagination and filtering |

**Query Parameters:**

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| limit | int | 20 | Max records to return (max 100) |
| offset | int | 0 | Skip N records |
| make | string | — | Filter by car make (partial match) |

**Example:** `GET /history?limit=5&make=Toyota`

**Success Response (200):**
```json
{
  "success": true,
  "data": {
    "total": 42,
    "limit": 5,
    "offset": 0,
    "records": [
      {
        "id": 42,
        "created_at": "2026-02-28T12:30:00",
        "input": {
          "Make": "Toyota",
          "Type": "Camry",
          "Year": 2019,
          ...
        },
        "output": {
          "predicted_price": 65000.0,
          "ci90_lower": 54750.0,
          "ci90_upper": 75250.0,
          "segment": "Mid-Range",
          "model_name": "LightGBM"
        }
      }
    ]
  },
  "error": null
}
```

---

### 4. Delete History Record

| | |
|---|---|
| **Method** | `DELETE` |
| **Path** | `/history/<id>` |
| **Description** | Delete a specific prediction record by ID |

**Example:** `DELETE /history/5`

**Success Response (200):**
```json
{
  "success": true,
  "data": { "deleted_id": 5 },
  "error": null
}
```

**Error Response (404):**
```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "NOT_FOUND",
    "message": "Record with id=5 not found",
    "details": null
  }
}
```

---

## Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| INVALID_JSON | 400 | Request body is not valid JSON |
| VALIDATION_ERROR | 400 | Input fields failed validation |
| NOT_FOUND | 404 | Record or resource not found |
| MODEL_NOT_FOUND | 500 | car_model.pkl is missing |
| PREDICTION_ERROR | 500 | Model prediction failed |
| INTERNAL_ERROR | 500 | Unexpected server error |

---

## Logging

All requests are logged to `logs/app.log` (rotating, max 5 MB) with:
- Timestamp, log level, module name
- Endpoint called, input summary
- Prediction result or error details
- Execution time for `/predict`

---

## Frontend Integration Notes

### CORS
CORS is enabled for all origins (development). For production, restrict in `create_app()`:
```python
CORS(app, origins=["https://your-frontend.com"])
```

### Example Fetch (JavaScript)
```javascript
const response = await fetch("http://localhost:5000/predict", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    Make: "Toyota",
    Type: "Camry",
    Year: 2019,
    Origin: "Saudi",
    Color: "White",
    Options: "Full",
    Engine_Size: 2.5,
    Fuel_Type: "Gas",
    Gear_Type: "Automatic",
    Mileage: 50000,
    Region: "Riyadh"
  })
});
const data = await response.json();
console.log(data.data.predicted_price);
```
