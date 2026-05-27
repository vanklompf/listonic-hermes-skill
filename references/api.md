# Listonic API Documentation

Base URL: `https://api.listonic.com/api`

**Note:** This integration is not affiliated with Listonic in any way. This API documentation was reverse-engineered from the Listonic web app for educational and personal use.

## Authentication

### Login with Email/Password
```
POST /api/loginextended?provider=password&autoMerge=1&autoDestruct=1
```

**Headers**:
```
Content-Type: application/x-www-form-urlencoded
clientauthorization: Bearer <base64 of listonicv2:fjdfsoj9874jdfhjkh34jkhffdfff>
```

The `clientauthorization` header uses base64 encoding of `listonicv2:fjdfsoj9874jdfhjkh34jkhffdfff`.

**Request Body** (form-urlencoded):
```
username=user@example.com
password=password
client_id=listonicv2
client_secret=fjdfsoj9874jdfhjkh34jkhffdfff
redirect_uri=https://listonicv2api.jestemkucharzem.pl
```

**Response**:
```json
{
  "access_token": "***",
  "token_type": "Bearer",
  "expires_in": 86399,
  "refresh_token": "***"
}
```

The `access_token` is used in subsequent requests via the `Authorization: Bearer ***` header.

### Login with Refresh Token
```
POST /api/loginextended?provider=refresh_token
```

**Headers**:
```
Content-Type: text/plain
clientauthorization: Bearer <base64 of listonicv2:fjdfsoj9874jdfhjkh34jkhffdfff>
```

**Request Body** (plain text):
```
refresh_token=YOUR_REFRESH_TOKEN
```

**Response**: Same as password login — new access_token and refresh_token.

### Anonymous Account
```
POST /api/anonymousaccount
```

Creates an anonymous account for unauthenticated users. Returns temporary credentials.

---

## Lists

### Get All Lists
```
GET /api/lists?includeShares=true&archive=false&includeItems=true
```

**Query Parameters**:
- `includeShares` (boolean): Include shared list information
- `archive` (boolean): Include archived lists
- `includeItems` (boolean): Include items in each list

**Response**: Array of list objects with items

### Get Single List
```
GET /api/lists/{listId}?includeShares=true
```

**Path Parameters**:
- `listId` (integer): The list ID

**Query Parameters**:
- `includeShares` (boolean): Include shared list information

### Create List
```
POST /api/lists
```

**Request Body**:
```json
{
  "Name": "List Name",
  "Active": 1,
  "SortMode": 0,
  "SortOrder": 4,
  "Shares": [],
  "Items": []
}
```

**Response**: 201 Created with the new list object

### Update List
```
PATCH /api/lists/{listId}
```

**Request Body**:
```json
{
  "Name": "Updated Name"
}
```

### Delete List
```
DELETE /api/lists/{listId}
```

Moves the list to trash.

---

## List Items

### Get List Items
```
GET /api/lists/{listId}/items
```

**Path Parameters**:
- `listId` (integer): The list ID

**Response**: Array of item objects

### Add Item to List
```
POST /api/lists/{listId}/items
```

**Path Parameters**:
- `listId` (integer): The list ID

**Request Body**:
```json
{
  "Name": "Item Name",
  "Amount": "1",
  "Unit": "kg",
  "Price": "3.99",
  "Description": "Optional description",
  "CategoryId": 123
}
```

**Response**: 201 Created with the new item object

### Update Item
```
PATCH /api/lists/{listId}/items/{itemId}
```

**Path Parameters**:
- `listId` (integer): The list ID
- `itemId` (integer): The item ID

**Request Body** (partial update):
```json
{
  "Checked": 1,
  "Name": "Updated Name",
  "Amount": "2"
}
```

Used for:
- Checking/unchecking items (toggle `Checked` between 1 and 0)
- Updating item details (name, quantity, unit, price, description, category)

### Delete Item
```
DELETE /api/lists/{listId}/items/{itemId}
```

**Path Parameters**:
- `listId` (integer): The list ID
- `itemId` (integer): The item ID

**Response**: 200 OK

### Delete Multiple Items
```
DELETE /api/lists/{listId}/multipleitems
```

**Request Body**: Array of item IDs
```json
[12345, 67890]
```

---

## Account

### Get User Info
```
GET /api/account/userinfo
```

Returns basic user information.

### Get User Profile
```
GET /api/account/profile
```

Returns detailed user profile information.

---

## Categories

### Get Categories
```
GET /api/categoriesv2
```

Returns list of product categories for organizing items.

### Get Category Icons
```
GET /api/categoryicons
```

Returns icons for categories.

---

## Other Endpoints

### Get Prompter (Suggestions)
```
GET /api/prompter
```

Returns product suggestions for the add product input.

---

## Authentication Headers

The API uses token-based authentication. After login, include the token in requests:

```
Authorization: Bearer <access_token>
```

Additional headers used by the mobile/web clients:
```
ClientAuthorization: Basic bGlzdG9uaWNhbmRyb2lkOmkxZldYd3dYTzZVSVdlemNaeWt4
Culture: pl-PL
RegionCode: PL
DeviceId: mcp-server-node
Version: a:8.34.1
```

---

## Field Naming Convention

The API uses **PascalCase** for all field names in both requests and responses:

### List Fields
- `Id` (string) - List ID
- `Name` - List name
- `Items` - Array of items
- `Active` (1/0) - Whether list is active
- `Deleted` (1/0) - Whether list is deleted
- `ItemsCount` - Number of items
- `SortMode` - Sort mode
- `SortOrder` - Sort order
- `Shares` - Array of share objects

### Item Fields
- `Id` (string) - Item ID
- `IdAsNumber` (int) - Numeric item ID
- `Name` - Item name
- `Checked` (1/0) - Whether item is checked
- `Amount` - Quantity (string)
- `Unit` - Unit of measurement
- `Price` - Price (float)
- `Description` - Item description
- `CategoryId` - Category ID

---

## API Behavior

- Creating an item: POST returns 201 Created
- Updating an item: PATCH returns 200 OK (empty body)
- Deleting an item: DELETE returns 200 OK
- Items can be checked/unchecked via PATCH with `Checked` field (1/0)
- All endpoints return JSON
- API uses HTTPS
- Firebase is used for remote config, installations, and push notifications
- The web app is built with Next.js
- List IDs and Item IDs are integers (e.g., 198563329, 10902813372)
