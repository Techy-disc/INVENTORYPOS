// ── Cart System ───────────────────────────────────────────────────────────────
let cartItems = [];

// Add item to cart directly (called when clicking "Out" button)
function openSellModal(id, name, maxQty, price) {
  const qty = 1; // Default quantity
  const unitPrice = parseFloat(price);
  const total = unitPrice * qty;

  // Check if part already in cart
  const existing = cartItems.find(item => item.part_id === id);
  if (existing) {
    // Check if adding more would exceed max quantity
    if (existing.quantity + qty > maxQty) {
      showToast(`Cannot add more. Only ${maxQty} units available.`, true);
      return;
    }
    existing.quantity += qty;
    existing.amount = existing.unit_price * existing.quantity;
    showToast(`Updated quantity in cart: ${existing.quantity}`, false);
  } else {
    cartItems.push({
      part_id: id,
      name: name,
      quantity: qty,
      unit_price: unitPrice,
      amount: total,
      max_qty: maxQty
    });
    showToast(`Added "${name}" to cart`, false);
  }

  updateCartBadge();
}

// Open cart modal (called when clicking cart icon)
function openCartModal() {
  if (cartItems.length === 0) {
    showToast('Cart is empty. Click "Out" on parts to add them.', true);
    return;
  }
  renderCart();
  openModal('sellModal');
}

function updateCartBadge() {
  const floatingCart = document.getElementById('floatingCart');
  const badge = document.getElementById('floatingCartBadge');
  const count = cartItems.length;
  
  if (count > 0) {
    badge.textContent = count;
    floatingCart.style.display = 'flex';
    // Add pulse animation
    badge.style.animation = 'none';
    setTimeout(() => {
      badge.style.animation = 'pulse 0.3s ease-in-out';
    }, 10);
  } else {
    floatingCart.style.display = 'none';
  }
}

function updateCartItemTotal() {
  const qty   = parseInt(document.getElementById('cartQty').value) || 0;
  const price = parseFloat(document.getElementById('cartUnitPrice').value) || 0;
  const max   = parseInt(document.getElementById('cartMaxQty').value) || 0;
  
  if (qty > max) {
    document.getElementById('cartQty').value = max;
    document.getElementById('cartItemTotal').value = (price * max).toFixed(2);
  } else {
    document.getElementById('cartItemTotal').value = (price * qty).toFixed(2);
  }
}

function addToCart() {
  const partId    = document.getElementById('cartPartId').value;
  const partName  = document.getElementById('cartPartName').value;
  const qty       = parseInt(document.getElementById('cartQty').value) || 0;
  const unitPrice = parseFloat(document.getElementById('cartUnitPrice').value) || 0;
  const total     = parseFloat(document.getElementById('cartItemTotal').value) || 0;
  const maxQty    = parseInt(document.getElementById('cartMaxQty').value) || 0;

  if (!partId || !partName) {
    showToast('Please select a part first', true);
    return;
  }
  if (qty <= 0 || qty > maxQty) {
    showToast(`Quantity must be between 1 and ${maxQty}`, true);
    return;
  }

  // Check if part already in cart
  const existing = cartItems.find(item => item.part_id === partId);
  if (existing) {
    existing.quantity += qty;
    existing.amount = existing.unit_price * existing.quantity;
  } else {
    cartItems.push({
      part_id: partId,
      name: partName,
      quantity: qty,
      unit_price: unitPrice,
      amount: total,
      max_qty: maxQty
    });
  }

  // Clear the add form
  document.getElementById('cartPartId').value    = '';
  document.getElementById('cartPartName').value  = '';
  document.getElementById('cartQty').value       = 1;
  document.getElementById('cartItemTotal').value = '';
  document.getElementById('cartQtyHint').textContent = '';

  renderCart();
  updateCartBadge();
  showToast('Added to cart');
}

function removeFromCart(index) {
  cartItems.splice(index, 1);
  renderCart();
  updateCartBadge();
  showToast('Removed from cart');
  
  // Close modal if cart is empty
  if (cartItems.length === 0) {
    closeModal('sellModal');
  }
}

function renderCart() {
  const tbody = document.getElementById('cartRows');
  const empty = document.getElementById('cartEmpty');
  const thead = document.getElementById('cartTableHead');
  const confirmBtn = document.getElementById('cartConfirmBtn');

  if (cartItems.length === 0) {
    tbody.innerHTML = '';
    empty.style.display = 'block';
    thead.style.display = 'none';
    confirmBtn.disabled = true;
    document.getElementById('cartGrandTotal').textContent = '$0.00';
    return;
  }

  empty.style.display = 'none';
  thead.style.display = '';
  confirmBtn.disabled = false;

  tbody.innerHTML = cartItems.map((item, idx) => `
    <tr style="border-bottom:1px solid var(--slate-100);">
      <td style="padding:8px 4px;color:var(--slate-700);font-weight:500;">
        ${item.name}
        <div style="font-size:.7rem;color:var(--slate-400);margin-top:2px;">Max: ${item.max_qty} available</div>
      </td>
      <td style="padding:8px 4px;text-align:center;">
        <input type="number" 
               value="${item.quantity}" 
               min="1" 
               max="${item.max_qty}"
               onchange="updateCartItemQty(${idx}, this.value)"
               style="width:60px;padding:4px 8px;border:1px solid var(--slate-300);border-radius:4px;text-align:center;font-size:.85rem;">
      </td>
      <td style="padding:8px 4px;text-align:right;color:var(--slate-500);font-size:.8rem;">$${item.unit_price.toFixed(2)}</td>
      <td style="padding:8px 4px;text-align:right;font-weight:600;color:var(--slate-800);">$${item.amount.toFixed(2)}</td>
      <td style="padding:8px 4px;text-align:center;">
        <button class="btn-icon" onclick="removeFromCart(${idx})" title="Remove" style="color:var(--red-500);">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>
        </button>
      </td>
    </tr>
  `).join('');

  const grandTotal = cartItems.reduce((sum, item) => sum + item.amount, 0);
  document.getElementById('cartGrandTotal').textContent = '$' + grandTotal.toFixed(2);
}

function updateCartItemQty(index, newQty) {
  const qty = parseInt(newQty) || 1;
  const item = cartItems[index];
  
  if (qty > item.max_qty) {
    showToast(`Only ${item.max_qty} units available`, true);
    renderCart(); // Reset to previous value
    return;
  }
  
  if (qty < 1) {
    showToast('Quantity must be at least 1', true);
    renderCart(); // Reset to previous value
    return;
  }
  
  item.quantity = qty;
  item.amount = item.unit_price * qty;
  renderCart();
}

function confirmCart() {
  if (cartItems.length === 0) {
    showToast('Cart is empty', true);
    return;
  }

  const customer = document.getElementById('cartCustomer').value.trim();
  const contact  = document.getElementById('cartContact').value.trim();

  const payload = {
    customer_name: customer,
    contact_number: contact,
    notes: 'Sold at counter',
    items: cartItems
  };

  showToast('Processing sale...');
  
  fetch('/inventory/api/sell/bulk', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  .then(r => r.json())
  .then(res => {
    if (res.success) {
      showToast('Sale completed!');
      printInvoice(res);
      // Clear cart and close modal
      cartItems = [];
      updateCartBadge();
      renderCart();
      closeModal('sellModal');
      // Clear customer fields
      document.getElementById('cartCustomer').value = '';
      document.getElementById('cartContact').value = '';
      setTimeout(() => location.reload(), 1000);
    } else {
      showToast(res.error || 'Sale failed', true);
    }
  })
  .catch(err => {
    showToast('Network error: ' + err.message, true);
  });
}

function printInvoice(invoiceData) {
  // Create a print window with the invoice
  const printWindow = window.open('', '_blank', 'width=800,height=600');
  
  const html = `
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <title>Invoice ${invoiceData.invoice_number}</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    body {
      font-family: 'Courier New', monospace;
      padding: 20mm;
      font-size: 12pt;
      line-height: 1.4;
    }
    .invoice-header {
      text-align: center;
      border-bottom: 2px solid #000;
      padding-bottom: 10px;
      margin-bottom: 20px;
    }
    .invoice-header h1 {
      font-size: 24pt;
      font-weight: bold;
      margin-bottom: 5px;
    }
    .invoice-header p {
      font-size: 10pt;
    }
    .invoice-info {
      display: flex;
      justify-content: space-between;
      margin-bottom: 20px;
      font-size: 11pt;
    }
    .invoice-info div {
      flex: 1;
    }
    .invoice-info strong {
      display: inline-block;
      width: 120px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      margin: 20px 0;
    }
    th {
      background: #f0f0f0;
      border: 1px solid #000;
      padding: 8px;
      text-align: left;
      font-weight: bold;
    }
    td {
      border: 1px solid #000;
      padding: 8px;
    }
    .text-right { text-align: right; }
    .text-center { text-align: center; }
    .total-row {
      font-weight: bold;
      background: #f9f9f9;
    }
    .footer {
      margin-top: 30px;
      padding-top: 15px;
      border-top: 1px solid #000;
      text-align: center;
      font-size: 10pt;
    }
    @media print {
      body { padding: 0; }
      .no-print { display: none; }
    }
  </style>
</head>
<body>
  <div class="invoice-header">
    <h1>GARAGE INVENTORY</h1>
    <p>Parts Sales Invoice</p>
  </div>

  <div class="invoice-info">
    <div>
      <p><strong>Invoice No:</strong> ${invoiceData.invoice_number}</p>
      <p><strong>Date:</strong> ${new Date(invoiceData.date).toLocaleString()}</p>
    </div>
    <div>
      <p><strong>Customer:</strong> ${invoiceData.customer_name || 'Walk-in Customer'}</p>
      <p><strong>Contact:</strong> ${invoiceData.contact_number || 'N/A'}</p>
    </div>
  </div>

  <table>
    <thead>
      <tr>
        <th style="width: 5%;">#</th>
        <th style="width: 40%;">Part Description</th>
        <th style="width: 15%;" class="text-center">Quantity</th>
        <th style="width: 20%;" class="text-right">Unit Price</th>
        <th style="width: 20%;" class="text-right">Amount</th>
      </tr>
    </thead>
    <tbody>
      ${invoiceData.items.map((item, idx) => `
        <tr>
          <td class="text-center">${idx + 1}</td>
          <td>
            ${item.name}
            ${item.brand ? `<br><small>Brand: ${item.brand}</small>` : ''}
            ${item.part_model ? `<br><small>Model: ${item.part_model}</small>` : ''}
            ${item.location ? `<br><small>Location: ${item.location}</small>` : ''}
          </td>
          <td class="text-center">${item.quantity}</td>
          <td class="text-right">$${item.unit_price.toFixed(2)}</td>
          <td class="text-right">$${item.amount.toFixed(2)}</td>
        </tr>
      `).join('')}
    </tbody>
    <tfoot>
      <tr class="total-row">
        <td colspan="4" class="text-right">GRAND TOTAL:</td>
        <td class="text-right">$${invoiceData.grand_total.toFixed(2)}</td>
      </tr>
    </tfoot>
  </table>

  ${invoiceData.notes ? `<p><strong>Notes:</strong> ${invoiceData.notes}</p>` : ''}

  <div class="footer">
    <p>Thank you for your business!</p>
    <p style="margin-top: 10px; font-size: 9pt;">This is a computer-generated invoice.</p>
  </div>

  <div class="no-print" style="text-align: center; margin-top: 30px;">
    <button onclick="window.print()" style="padding: 10px 20px; font-size: 14pt; cursor: pointer;">Print Invoice</button>
    <button onclick="window.close()" style="padding: 10px 20px; font-size: 14pt; cursor: pointer; margin-left: 10px;">Close</button>
  </div>

  <script>
    // Auto-print after a short delay
    setTimeout(() => {
      window.print();
    }, 500);
  </script>
</body>
</html>
  `;

  printWindow.document.write(html);
  printWindow.document.close();
}
