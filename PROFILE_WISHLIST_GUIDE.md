# TRADO - Profile & Wishlist Feature Guide

## Overview

This guide explains the new Profile Management and Wishlist features added to the TRADO marketplace application.

---

## Features

### 1. **Profile Management**
Users can now update and manage their profile information including:
- First Name & Last Name
- Email Address
- Phone Number
- Bio/About
- Address, City & Zip Code
- Profile Picture (ready for future implementation)

### 2. **Wishlist System**
Users can create and maintain a personal wishlist of items they want to buy:
- Add products to wishlist
- View all wishlist items
- Remove items from wishlist
- Track wishlist count on profile
- Persistent storage (database + local cache)

---

## Database Schema

### New/Updated Tables

#### `users` table (extended)
```sql
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    first_name TEXT,
    last_name TEXT,
    phone TEXT,
    bio TEXT,
    profile_picture TEXT,
    address TEXT,
    city TEXT,
    zip_code TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
)
```

#### `wishlist` table (new)
```sql
CREATE TABLE wishlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    product_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    product_price REAL,
    product_image TEXT,
    added_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
)
```

---

## API Endpoints

### User Profile Endpoints

#### Get User Profile
```
GET /api/profile/<user_id>

Response (200):
{
  "id": 1,
  "username": "johndoe",
  "email": "john@example.com",
  "first_name": "John",
  "last_name": "Doe",
  "phone": "+1 (555) 123-4567",
  "bio": "...",
  "address": "123 Main Street",
  "city": "New York",
  "zip_code": "10001",
  "profile_picture": null,
  "created_at": "2024-01-15T10:30:00"
}
```

#### Update User Profile
```
PUT /api/profile/<user_id>

Request Body:
{
  "first_name": "John",
  "last_name": "Doe",
  "phone": "+1 (555) 123-4567",
  "bio": "...",
  "address": "123 Main Street",
  "city": "New York",
  "zip_code": "10001"
}

Response (200):
{
  "message": "Profile updated successfully"
}
```

### Wishlist Endpoints

#### Get User's Wishlist
```
GET /api/wishlist/<user_id>

Response (200):
[
  {
    "id": 1,
    "product_id": "prod_123",
    "product_name": "Vintage Bicycle",
    "product_price": 89.99,
    "product_image": null,
    "added_at": "2024-03-20T15:30:00"
  },
  ...
]
```

#### Add Item to Wishlist
```
POST /api/wishlist

Request Body:
{
  "user_id": 1,
  "product_id": "prod_123",
  "product_name": "Vintage Bicycle",
  "product_price": 89.99,
  "product_image": null
}

Response (201):
{
  "message": "Item added to wishlist"
}
```

#### Remove Item from Wishlist
```
DELETE /api/wishlist/<wishlist_item_id>

Response (200):
{
  "message": "Item removed from wishlist"
}
```

#### Check if Product is in Wishlist
```
GET /api/wishlist/check/<user_id>/<product_id>

Response (200):
{
  "in_wishlist": true
}
```

---

## JavaScript Functions

### User Profile Functions

#### Load Profile
```javascript
loadProfile()
// Loads user profile data from localStorage/API and populates the form
```

#### Update Profile
```javascript
// Form submission automatically calls the update function
document.getElementById('profileForm').addEventListener('submit', ...);
```

#### Reset Form
```javascript
resetForm()
// Resets form to current saved values
```

### Wishlist Functions

#### Get Current User ID
```javascript
const userId = getCurrentUserId();
// Returns the user ID from localStorage
```

#### Get Local Wishlist
```javascript
const items = getLocalWishlist();
// Returns array of wishlist items from localStorage
```

#### Add to Wishlist (API)
```javascript
await addToWishlistAPI({
  product_id: 'prod_123',
  product_name: 'Vintage Bicycle',
  product_price: 89.99,
  product_image: null
});
// Adds item to wishlist and shows notification
```

#### Remove from Wishlist (API)
```javascript
await removeFromWishlistAPI(itemId);
// Removes item from wishlist
```

#### Get Wishlist Items (API)
```javascript
const items = await getWishlistAPI();
// Fetches all wishlist items for current user
```

#### Check if Item is in Wishlist
```javascript
const inWishlist = await isInWishlistAPI(productId);
// Returns boolean indicating if product is in wishlist
```

#### Toggle Wishlist Item
```javascript
await toggleWishlistAPI(item);
// Adds or removes item from wishlist based on current state
```

#### Load Wishlist Display
```javascript
loadWishlist()
// Loads and displays all wishlist items in the profile page
```

#### Remove from Wishlist Display
```javascript
removeFromWishlist(itemId)
// Removes item from wishlist and updates display
```

---

## Usage Examples

### Example 1: Add Item to Wishlist from Browse Page

```html
<!-- In browse-products.html -->
<button onclick="addToWishlistAPI({
  product_id: 'prod_789',
  product_name: 'Leather Jacket',
  product_price: 45.00,
  product_image: null
})">Add to Wishlist ❤️</button>
```

### Example 2: Access Profile Page

1. User clicks "Profile" in navigation
2. User is redirected to `/profile`
3. Profile data loads automatically
4. User can:
   - Edit profile information in "Profile Information" tab
   - View wishlist items in "My Wishlist" tab
   - Remove items from wishlist

### Example 3: Update User Profile

```javascript
// Form automatically handles updates
// When user submits the profile form:
// 1. Form data is collected
// 2. PUT request sent to /api/profile/<user_id>
// 3. Success notification shown
// 4. Profile reloads with new data
```

---

## Integration Notes

### Frontend Integration

To integrate wishlist functionality on other pages:

1. **Include script.js**
   ```html
   <script src="/assets/script.js"></script>
   ```

2. **Store User ID on Login**
   ```javascript
   // In login.html or after successful login:
   localStorage.setItem('userId', userId);
   ```

3. **Add Wishlist Button to Products**
   ```html
   <button onclick="addToWishlistAPI({
     product_id: product.id,
     product_name: product.name,
     product_price: product.price,
     product_image: product.image
   })">Add to Wishlist</button>
   ```

### Backend Integration

To integrate with existing authentication:

1. Update endpoints to use actual session/JWT authentication instead of user_id in request
2. Extract user_id from authentication token
3. Validate user owns the profile/wishlist being accessed

---

## Features Ready for Implementation

The following can be easily added:

1. **Profile Picture Upload**
   - Add file upload input in profile form
   - Store image path in database
   - Display avatar from image

2. **Wishlist Sharing**
   - Generate shareable links
   - Create public/private wishlist settings

3. **Wishlist Analytics**
   - Most wishlisted items
   - Category statistics
   - Price tracking

4. **Email Notifications**
   - Alert when item price drops
   - Weekly wishlist summary
   - Item back in stock notification

5. **Advanced Profile Features**
   - User verification badges
   - Seller ratings and reviews
   - Trust score system

---

## Testing

### Test the Profile Page

1. Navigate to `http://localhost:5000/profile`
2. Verify profile form loads with sample data
3. Edit profile information and click "Save Changes"
4. Switch to "My Wishlist" tab
5. Verify sample wishlist items display
6. Click "Remove" button to test removal

### Test Wishlist API with curl

```bash
# Get wishlist
curl http://localhost:5000/api/wishlist/1

# Add to wishlist
curl -X POST http://localhost:5000/api/wishlist \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "product_id": "prod_123",
    "product_name": "Test Item",
    "product_price": 99.99
  }'

# Remove from wishlist
curl -X DELETE http://localhost:5000/api/wishlist/1
```

---

## File Locations

- **Profile HTML**: `templates/profile.html`
- **Flask Backend**: `app.py` (lines with `/api/profile` and `/api/wishlist`)
- **Database**: `users.db` (created by `create_db.py`)
- **JavaScript Functions**: `script.js` (Wishlist section)

---

## Future Enhancements

- Real-time wishlist sync across tabs/devices
- Wishlist export to PDF/Email
- Wishlist collaboration with friends
- Price drop alerts
- Automatic item archiving when sold
- Wishlist versioning/history

