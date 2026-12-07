// GIGASEEK Main JavaScript

console.log('⛧ GIGASEEK OSINT Framework ⛧');
console.log('Creator: Anonymous-beta');

// Global functions
function showNotification(message, type = 'info') {
    const colors = {
        info: '#00bfff',
        success: '#00ff00',
        warning: '#ffa500',
        error: '#ff0000'
    };
    
    const notification = document.createElement('div');
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 1rem 1.5rem;
        background: #1a1a1a;
        border: 1px solid ${colors[type]};
        border-radius: 4px;
        color: ${colors[type]};
        z-index: 1000;
        animation: slideIn 0.3s ease;
    `;
    
    notification.textContent = message;
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

// Animations
const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from { transform: translateX(100%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
    @keyframes slideOut {
        from { transform: translateX(0); opacity: 1; }
        to { transform: translateX(100%); opacity: 0; }
    }
`;
document.head.appendChild(style);
