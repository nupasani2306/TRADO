/**
 * TRADO - Shared JavaScript Utilities
 * Common functions used across TRADO marketplace pages
 */

// ========================================
// LOCAL STORAGE MANAGEMENT
// ========================================

/**
 * Get all products from localStorage
 * @returns {Array} Array of product objects
 */
function getAllProducts() {
    const stored = localStorage.getItem('tradoProducts');
    return stored ? JSON.parse(stored) : [];
}

/**
 * Save product to localStorage
 * @param {Object} product - Product object to save
 */
function saveProduct(product) {
    const products = getAllProducts();
    products.push(product);
    localStorage.setItem('tradoProducts', JSON.stringify(products));
}

/**
 * Delete product from localStorage
 * @param {Number} productId - ID of product to delete
 */
function deleteProduct(productId) {
    let products = getAllProducts();
    products = products.filter(p => p.id !== productId);
    localStorage.setItem('tradoProducts', JSON.stringify(products));
}

/**
 * Update product in localStorage
 * @param {Number} productId - ID of product to update
 * @param {Object} updates - Object with properties to update
 */
function updateProduct(productId, updates) {
    let products = getAllProducts();
    const index = products.findIndex(p => p.id === productId);
    if (index !== -1) {
        products[index] = { ...products[index], ...updates };
        localStorage.setItem('tradoProducts', JSON.stringify(products));
    }
}

/**
 * Get single product by ID from localStorage
 * @param {Number} productId - ID of product to retrieve
 * @returns {Object|null} Product object or null if not found
 */
function getProductById(productId) {
    const products = getAllProducts();
    return products.find(p => p.id === productId) || null;
}

// ========================================
// FORM VALIDATION UTILITIES
// ========================================

/**
 * Validate email format
 * @param {String} email - Email to validate
 * @returns {Boolean} True if valid
 */
function validateEmail(email) {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(email);
}

/**
 * Validate phone number format (Supports Indian format: +91 or 0 followed by 10 digits)
 * @param {String} phone - Phone number to validate
 * @returns {Boolean} True if valid
 */
function validatePhone(phone) {
    // Indian phone format: +91-9999999999, +919999999999, 09999999999, 9999999999
    const phoneRegex = /^(\+91[\-\s]?|0)?[6-9]\d{9}$/;
    return phoneRegex.test(phone.replace(/\s/g, ''));
}

/**
 * Format phone number to Indian format
 * @param {String} phone - Phone number to format
 * @returns {String} Formatted phone number
 */
function formatPhoneToIndian(phone) {
    const cleaned = phone.replace(/\D/g, '');
    
    // If starts with 91, it already has country code
    if (cleaned.startsWith('91')) {
        return '+91-' + cleaned.substring(2, 5) + '-' + cleaned.substring(5, 8) + '-' + cleaned.substring(8);
    }
    
    // If starts with 0, remove it and add country code
    if (cleaned.startsWith('0')) {
        const without0 = cleaned.substring(1);
        return '+91-' + without0.substring(0, 3) + '-' + without0.substring(3, 6) + '-' + without0.substring(6);
    }
    
    // Just 10 digits
    if (cleaned.length === 10) {
        return '+91-' + cleaned.substring(0, 3) + '-' + cleaned.substring(3, 6) + '-' + cleaned.substring(6);
    }
    
    return phone; // Return as-is if format is unclear
}

/**
 * Validate price
 * @param {Number} price - Price to validate
 * @returns {Boolean} True if valid
 */
function validatePrice(price) {
    const numPrice = parseFloat(price);
    return !isNaN(numPrice) && numPrice > 0;
}

/**
 * Show error message for form field
 * @param {String} fieldId - ID of form field
 * @param {String} message - Error message to display
 */
function showFieldError(fieldId, message) {
    const field = document.getElementById(fieldId);
    if (!field) return;

    const formGroup = field.closest('.form-group');
    if (formGroup) {
        formGroup.classList.add('error');
        const errorMessage = formGroup.querySelector('.error-message');
        if (errorMessage) {
            errorMessage.textContent = message;
        }
    }
}

/**
 * Clear error messages from a form
 * @param {String} formId - ID of form to clear errors from
 */
function clearFormErrors(formId) {
    const form = document.getElementById(formId);
    if (!form) return;

    const errorGroups = form.querySelectorAll('.form-group.error');
    errorGroups.forEach(group => {
        group.classList.remove('error');
    });

    const errorMessages = form.querySelectorAll('.error-message');
    errorMessages.forEach(msg => {
        msg.textContent = '';
    });
}

// ========================================
// DOM UTILITIES
// ========================================

/**
 * Show element with smooth animation
 * @param {HTMLElement} element - Element to show
 * @param {String} display - CSS display value (default: 'block')
 */
function showElement(element, display = 'block') {
    if (!element) return;
    element.style.display = display;
    element.classList.add('show');
}

/**
 * Hide element with smooth animation
 * @param {HTMLElement} element - Element to hide
 */
function hideElement(element) {
    if (!element) return;
    element.classList.remove('show');
    setTimeout(() => {
        element.style.display = 'none';
    }, 300);
}

/**
 * Toggle element visibility
 * @param {HTMLElement} element - Element to toggle
 * @param {String} display - CSS display value (default: 'block')
 */
function toggleElement(element, display = 'block') {
    if (!element) return;
    if (element.style.display === 'none') {
        showElement(element, display);
    } else {
        hideElement(element);
    }
}

// ========================================
// FILE HANDLING UTILITIES
// ========================================

/**
 * Check if file is a valid image
 * @param {File} file - File to check
 * @returns {Boolean} True if valid image
 */
function isValidImageFile(file) {
    const validTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/webp'];
    return validTypes.includes(file.type);
}

/**
 * Check if file size is within limit
 * @param {File} file - File to check
 * @param {Number} maxSizeMB - Maximum file size in MB (default: 5)
 * @returns {Boolean} True if file size is valid
 */
function isValidFileSize(file, maxSizeMB = 5) {
    const maxBytes = maxSizeMB * 1024 * 1024;
    return file.size <= maxBytes;
}

/**
 * Convert file to base64 string
 * @param {File} file - File to convert
 * @returns {Promise} Promise resolving to base64 string
 */
function fileToBase64(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = reject;
        reader.readAsDataURL(file);
    });
}

// ========================================
// STRING & TEXT UTILITIES
// ========================================

/**
 * Truncate text to specified length
 * @param {String} text - Text to truncate
 * @param {Number} length - Maximum length (default: 50)
 * @returns {String} Truncated text with ellipsis
 */
function truncateText(text, length = 50) {
    if (!text || text.length <= length) return text;
    return text.substring(0, length) + '...';
}

/**
 * Format price as currency
 * @param {Number} price - Price to format
 * @param {String} currency - Currency symbol (default: '$')
 * @returns {String} Formatted price string
 */
function formatPrice(price, currency = '$') {
    return `${currency}${parseFloat(price).toFixed(2)}`;
}

/**
 * Format date to readable string
 * @param {String|Date} date - Date to format
 * @param {String} locale - Locale string (default: 'en-US')
 * @returns {String} Formatted date string
 */
function formatDate(date, locale = 'en-US') {
    const dateObj = typeof date === 'string' ? new Date(date) : date;
    return dateObj.toLocaleDateString(locale);
}

/**
 * Capitalize first letter of string
 * @param {String} text - Text to capitalize
 * @returns {String} Capitalized text
 */
function capitalizeFirst(text) {
    if (!text) return '';
    return text.charAt(0).toUpperCase() + text.slice(1);
}

// ========================================
// NOTIFICATION UTILITIES
// ========================================

/**
 * Show temporary notification message
 * @param {String} message - Message to display
 * @param {String} type - Type of notification ('success', 'error', 'info')
 * @param {Number} duration - Duration to show in milliseconds (default: 3000)
 */
function showNotification(message, type = 'info', duration = 3000) {
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;
    notification.style.cssText = `
        position: fixed;
        top: 2rem;
        right: 1rem;
        padding: 1rem 1.5rem;
        background: ${getNotificationColor(type)};
        color: white;
        border-radius: 8px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
        z-index: 2000;
        animation: slideIn 0.3s ease;
        max-width: 300px;
    `;

    document.body.appendChild(notification);

    setTimeout(() => {
        notification.style.animation = 'fadeOut 0.3s ease';
        setTimeout(() => notification.remove(), 300);
    }, duration);
}

/**
 * Get notification color based on type
 * @param {String} type - Notification type
 * @returns {String} Color value
 */
function getNotificationColor(type) {
    const colors = {
        success: '#10b981',
        error: '#ef4444',
        info: '#3b82f6',
        warning: '#f59e0b'
    };
    return colors[type] || colors.info;
}

// ========================================
// API & DATA UTILITIES
// ========================================

/**
 * Simulate API call with delay
 * @param {Number} delay - Delay in milliseconds (default: 1000)
 * @returns {Promise} Resolves after delay
 */
function simulateAPICall(delay = 1000) {
    return new Promise(resolve => setTimeout(resolve, delay));
}

/**
 * Deep clone object
 * @param {Object} obj - Object to clone
 * @returns {Object} Cloned object
 */
function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
}

// ========================================
// EVENT UTILITIES
// ========================================

/**
 * Debounce function to limit execution frequency
 * @param {Function} func - Function to debounce
 * @param {Number} delay - Delay in milliseconds (default: 300)
 * @returns {Function} Debounced function
 */
function debounce(func, delay = 300) {
    let timeoutId;
    return function(...args) {
        clearTimeout(timeoutId);
        timeoutId = setTimeout(() => func(...args), delay);
    };
}

/**
 * Throttle function to limit execution frequency
 * @param {Function} func - Function to throttle
 * @param {Number} delay - Delay in milliseconds (default: 300)
 * @returns {Function} Throttled function
 */
function throttle(func, delay = 300) {
    let lastExecution = 0;
    return function(...args) {
        const now = Date.now();
        if (now - lastExecution >= delay) {
            func(...args);
            lastExecution = now;
        }
    };
}

// ========================================
// LOCAL STORAGE UTILITIES
// ========================================

/**
 * Get item from localStorage with fallback
 * @param {String} key - Key to retrieve
 * @param {*} defaultValue - Default value if not found
 * @returns {*} Retrieved value or default
 */
function getFromStorage(key, defaultValue = null) {
    const item = localStorage.getItem(key);
    if (item === null) return defaultValue;
    try {
        return JSON.parse(item);
    } catch {
        return item;
    }
}

/**
 * Save item to localStorage
 * @param {String} key - Key to save
 * @param {*} value - Value to save (will be JSON stringified)
 */
function saveToStorage(key, value) {
    try {
        localStorage.setItem(key, JSON.stringify(value));
    } catch (error) {
        console.error('Error saving to localStorage:', error);
    }
}

// ========================================
// WISHLIST UTILITIES
// ========================================

/**
 * Get current user ID (stored in localStorage)
 * @returns {Number|null} User ID or null if not logged in
 */
function getCurrentUserId() {
    return getFromStorage('userId', null);
}

/**
 * Get user's local wishlist from localStorage
 * @returns {Array} Array of wishlist item objects
 */
function getLocalWishlist() {
    return getFromStorage('wishlist', []);
}

/**
 * Save wishlist to localStorage
 * @param {Array} items - Array of wishlist items
 */
function saveLocalWishlist(items) {
    saveToStorage('wishlist', items);
}

/**
 * Add item to wishlist (API call)
 * @param {Object} item - Item object with product_id, product_name, product_price, product_image
 * @returns {Promise} Promise resolving to API response
 */
async function addToWishlistAPI(item) {
    const userId = getCurrentUserId();
    if (!userId) {
        showNotification('Please login to add items to wishlist', 'error');
        window.location.href = '/login';
        return null;
    }

    try {
        const response = await fetch('/api/wishlist', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                user_id: userId,
                product_id: item.product_id,
                product_name: item.product_name,
                product_price: item.product_price,
                product_image: item.product_image || null
            })
        });

        if (!response.ok) {
            throw new Error('Failed to add to wishlist');
        }

        const data = await response.json();
        showNotification(`"${item.product_name}" added to wishlist!`, 'success');
        
        // Also save to local storage for offline access
        const localWishlist = getLocalWishlist();
        localWishlist.push(item);
        saveLocalWishlist(localWishlist);

        return data;
    } catch (error) {
        console.error('Error adding to wishlist:', error);
        showNotification('Failed to add item to wishlist', 'error');
        return null;
    }
}

/**
 * Remove item from wishlist (API call)
 * @param {Number} itemId - Wishlist item ID
 * @returns {Promise} Promise resolving to API response
 */
async function removeFromWishlistAPI(itemId) {
    const userId = getCurrentUserId();
    if (!userId) return null;

    try {
        const response = await fetch(`/api/wishlist/${itemId}`, {
            method: 'DELETE',
            headers: {
                'Content-Type': 'application/json'
            }
        });

        if (!response.ok) {
            throw new Error('Failed to remove from wishlist');
        }

        showNotification('Item removed from wishlist', 'success');
        
        // Update local wishlist
        let localWishlist = getLocalWishlist();
        localWishlist = localWishlist.filter(item => item.id !== itemId);
        saveLocalWishlist(localWishlist);

        return await response.json();
    } catch (error) {
        console.error('Error removing from wishlist:', error);
        showNotification('Failed to remove item from wishlist', 'error');
        return null;
    }
}

/**
 * Get user's wishlist items (API call)
 * @returns {Promise} Promise resolving to array of wishlist items
 */
async function getWishlistAPI() {
    const userId = getCurrentUserId();
    if (!userId) {
        return getLocalWishlist(); // Return local wishlist if not logged in
    }

    try {
        const response = await fetch(`/api/wishlist/${userId}`);
        
        if (!response.ok) {
            throw new Error('Failed to fetch wishlist');
        }

        const data = await response.json();
        saveLocalWishlist(data); // Cache in localStorage
        return data;
    } catch (error) {
        console.error('Error fetching wishlist:', error);
        return getLocalWishlist(); // Fallback to local wishlist
    }
}

/**
 * Check if item is in wishlist
 * @param {Number} productId - Product ID to check
 * @returns {Promise} Promise resolving to boolean
 */
async function isInWishlistAPI(productId) {
    const userId = getCurrentUserId();
    if (!userId) {
        const localWishlist = getLocalWishlist();
        return localWishlist.some(item => item.product_id === productId);
    }

    try {
        const response = await fetch(`/api/wishlist/check/${userId}/${productId}`);
        
        if (!response.ok) {
            throw new Error('Failed to check wishlist');
        }

        const data = await response.json();
        return data.in_wishlist;
    } catch (error) {
        console.error('Error checking wishlist:', error);
        return false;
    }
}

/**
 * Toggle item in wishlist
 * @param {Object} item - Item object
 * @returns {Promise} Promise resolving based on action taken
 */
async function toggleWishlistAPI(item) {
    const inWishlist = await isInWishlistAPI(item.product_id);
    
    if (inWishlist) {
        return await removeFromWishlistAPI(item.id);
    } else {
        return await addToWishlistAPI(item);
    }
}

// ========================================
// USER PROFILE UTILITIES
// ========================================

/**
 * Get the saved user profile
 * @returns {Object|null}
 */
function getUserProfile() {
    return getFromStorage('userProfile', null);
}

/**
 * Save user profile to storage
 * @param {Object} profile
 */
function saveUserProfile(profile) {
    saveToStorage('userProfile', profile);
}

// ========================================
// WISHLIST UTILITIES
// ========================================

/**
 * Get wishlist array
 * @returns {Array}
 */
function getWishlist() {
    return getFromStorage('userWishlist', []);
}

/**
 * Save wishlist array
 * @param {Array} list
 */
function saveWishlist(list) {
    saveToStorage('userWishlist', list);
}

/**
 * Add an item to wishlist
 * @param {Object} item
 */
function addWishlistItem(item) {
    const list = getWishlist();
    list.unshift(item);
    saveWishlist(list);
}

/**
 * Remove wishlist item by index
 * @param {Number} index
 */
function removeWishlistItem(index) {
    const list = getWishlist();
    if (index < 0 || index >= list.length) return;
    list.splice(index, 1);
    saveWishlist(list);
}

/**
 * Render wishlist into container with id `wishlistItems` if present
 */
function renderWishlist() {
    const container = document.getElementById('wishlistItems');
    if (!container) return;
    const list = getWishlist();
    container.innerHTML = '';
    if (list.length === 0) {
        const li = document.createElement('li');
        li.style.padding = '0.75rem';
        li.style.border = '1px dashed #e5e7eb';
        li.style.borderRadius = '8px';
        li.textContent = 'No items yet.';
        container.appendChild(li);
        return;
    }

    list.forEach((item, idx) => {
        const li = document.createElement('li');
        li.style.display = 'flex';
        li.style.justifyContent = 'space-between';
        li.style.alignItems = 'center';
        li.style.padding = '0.75rem';
        li.style.border = '1px solid #f3f4f6';
        li.style.borderRadius = '8px';

        const left = document.createElement('div');
        left.style.display = 'flex';
        left.style.flexDirection = 'column';
        const title = document.createElement('strong');
        title.textContent = item.text || 'Untitled';
        const meta = document.createElement('small');
        meta.style.color = 'var(--color-neutral-grey)';
        meta.textContent = item.addedAt ? formatDate(item.addedAt) : '';
        left.appendChild(title);
        left.appendChild(meta);

        const actions = document.createElement('div');
        const del = document.createElement('button');
        del.textContent = 'Remove';
        del.className = 'btn-login';
        del.style.padding = '0.4rem 0.6rem';
        del.style.borderRadius = '6px';
        del.addEventListener('click', () => {
            removeWishlistItem(idx);
            renderWishlist();
            showNotification('Removed from wishlist', 'info');
        });
        actions.appendChild(del);

        li.appendChild(left);
        li.appendChild(actions);
        container.appendChild(li);
    });
}

/**
 * Remove item from localStorage
 * @param {String} key - Key to remove
 */
function removeFromStorage(key) {
    localStorage.removeItem(key);
}

/**
 * Clear all localStorage
 */
function clearStorage() {
    localStorage.clear();
}

// ========================================
// PAGE READY CHECK
// ========================================

/**
 * Show message on page load
 */
document.addEventListener('DOMContentLoaded', function() {
    console.log('TRADO marketplace loaded successfully');
});
