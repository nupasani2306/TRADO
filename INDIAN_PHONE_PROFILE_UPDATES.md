# Indian Phone Format & Profile Picture Upload - Updates

## Overview
Updated TRADO profile system to support Indian phone numbers and profile picture uploads.

---

## Changes Made

### 1. **Phone Number Support - Indian Format**

#### Updated Validation (script.js)
- **Indian Phone Formats Supported:**
  - `+91-9999999999` (with country code and dashes)
  - `+919999999999` (with country code, no dashes)
  - `09999999999` (with leading 0)
  - `9999999999` (just 10 digits)
  
- **Validation Rules:**
  - Must be a valid Indian mobile number (starts with 6-9)
  - Country code: +91
  - Total 10 digits after country code

#### Phone Formatting Function
```javascript
formatPhoneToIndian(phone) 
// Automatically formats any Indian phone number to: +91-XXX-XXX-XXXX
```

#### Profile Form Updates
- Placeholder: `+91-9999999999 or 9999999999`
- Label: "Phone Number (Indian)"
- Validation on form submit

### 2. **Profile Picture Upload**

#### Frontend Features (profile.html)
- File input field for image upload
- Real-time preview of selected image
- Supported formats: JPG, PNG, GIF, WebP
- Max file size: 5MB
- Remove button to clear selection
- Validation messages for file errors

#### Backend API Endpoints (app.py)

**Upload Profile Picture**
```
POST /api/profile/<user_id>/picture
Content-Type: multipart/form-data

File: image file

Response (200):
{
  "message": "Profile picture uploaded successfully",
  "picture_url": "/assets/profile_pictures/user_1_1711270800.jpg"
}
```

**Delete Profile Picture**
```
DELETE /api/profile/<user_id>/picture

Response (200):
{
  "message": "Profile picture deleted successfully"
}
```

#### Storage
- Profile pictures stored in: `static/profile_pictures/`
- Filename format: `user_{id}_{timestamp}.{ext}`
- Automatic directory creation on startup

### 3. **JavaScript Functions Added**

#### Phone Validation
```javascript
// Validate Indian phone number
validatePhone(phone)
// Returns: Boolean

// Format to Indian phone format
formatPhoneToIndian(phone)
// Returns: String "+91-XXX-XXX-XXXX"
```

#### Profile Picture Handling
```javascript
// Preview image before upload
previewProfilePicture(event)

// Remove selected image
removeProfilePicture()

// Upload to server
uploadProfilePicture(file, userId)
```

### 4. **Sample Data Updated**
- Changed from US sample data to Indian
- Sample user: Rajesh Kumar
- Sample phone: +91-9876543210
- Sample city: Mumbai
- Sample zip: 400001

---

## File Changes

### Modified Files:
1. **script.js**
   - Updated `validatePhone()` for Indian format
   - Added `formatPhoneToIndian()` function

2. **templates/profile.html**
   - Updated phone input placeholder
   - Added profile picture upload input
   - Added file type and size help text
   - Updated sample data to Indian format
   - Added `previewProfilePicture()` function
   - Added `removeProfilePicture()` function
   - Added `uploadProfilePicture()` function
   - Updated form submission to validate and format phone

3. **app.py**
   - Added file upload imports (werkzeug)
   - Created profile pictures directory
   - Added `allowed_file()` validation
   - Added `POST /api/profile/<id>/picture` endpoint
   - Added `DELETE /api/profile/<id>/picture` endpoint

### New Directories:
- `static/profile_pictures/` - Stores user profile images

---

## Usage

### For Users:
1. Go to Profile page
2. Edit profile section
3. Enter phone in format: `+91-9999999999` or `9999999999`
4. Click on file input to upload profile picture
5. Preview shows before saving
6. Click "Save Changes" to update profile

### For Developers:
```python
# Validate phone
if validatePhone(phone_string):
    formatted = formatPhoneToIndian(phone_string)
    # Use formatted phone
```

---

## Validation Rules

### Phone Number:
- Minimum: 10 digits (mobile numbers only, no landline)
- Maximum: 13 characters (with +91-)
- Valid starting digits: 6-9 (not 0-5)
- Country code: +91 (optional in input, recommended)

### Profile Picture:
- Formats: JPG, JPEG, PNG, GIF, WebP
- Max size: 5MB
- Auto-resized and optimized on display
- Stored in database as URL

---

## Testing

```bash
# Test phone validation
validatePhone("+91-9876543210")  # true
validatePhone("9876543210")      # true
validatePhone("08765432101")     # false (starts with 0-5)
validatePhone("+1-555-123-4567") # false (US format)

# Test phone formatting
formatPhoneToIndian("9876543210")
// Returns: "+91-987-654-3210"

formatPhoneToIndian("+919876543210")
// Returns: "+91-987-654-3210"

formatPhoneToIndian("09876543210")
// Returns: "+91-987-654-3210"
```

---

## Security Considerations

1. **File Upload:**
   - Whitelist only allowed extensions
   - Secure filename generation with timestamp
   - File size limit (5MB)
   - Stored outside web root in future

2. **Phone Number:**
   - No sensitive data stored
   - Validated before storage
   - Formatted consistently

3. **Database:**
   - SQL injection protection via parameterized queries
   - User ID required for all profile operations

---

## Future Enhancements

1. **Image Optimization**
   - Auto-resize large images
   - Convert to WebP format
   - Generate thumbnails

2. **Phone Features**
   - Phone number verification via OTP
   - WhatsApp integration
   - SMS notifications

3. **Profile Pictures**
   - Crop/rotate before upload
   - Multiple profile pictures
   - Picture history

4. **Data Privacy**
   - Encrypt stored phone numbers
   - GDPR compliance
   - Data export functionality

---

## Support Files
- Database schema includes `profile_picture` field (already added)
- `users.db` stores profile information
- Static assets served from `static/` directory
