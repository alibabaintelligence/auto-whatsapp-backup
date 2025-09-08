# WhatsApp Endpoints & Statuses Documentation

## Overview

This document explains exactly what each WhatsApp endpoint expects, the complete flow for each operation, and the specific status values that must be sent for different order operations.

## Phone Number Handling

**All endpoints now use sophisticated phone number normalization via `phone_utils.py`:**

- **Input Formats Supported**: 
  - E.164: `+5218342870544`
  - Mexican local: `834 287 0544` (assumes +52)
  - Legacy Mexican: `52 1 834 287 0544` (removes "1")
  - International: `1 650 253 0000` (assumes +1)
  - Integer: `528342870544`
  - Various separators: `52-834-287-0544`, `(52) 834 287 0544`

- **Output Format**: Always E.164 (`+5218342870544`) for WhatsApp API
- **Default Region**: Mexico (MX) for numbers without country code
- **Validation**: Robust parsing with multiple fallback strategies

## Endpoint Summary

| Endpoint | Method | Purpose | Status Values |
|----------|--------|---------|---------------|
| `/send-confirmed-order-manual` | POST | Order confirmation | `"accept"` |
| `/send-order-status-change` | POST | Status updates | `"ready"`, `"sent"`, `"delivered"`, `"deny"`, `"canceled"` |
| `/send-message` | POST | Generic messaging | Various types |

---

## 1. Order Confirmation Endpoint

### **Endpoint**: `POST /send-confirmed-order-manual`

### **Purpose**: Send order confirmation when a new order is created

### **Request Body**:
```json
{
  "to_phone_number": "+1234567890",
  "restaurant_name": "Todo Empanadas",
  "order_id": "TE-PH-20250101120000",
  "customer_name": "Jose Maria Rodriguez",
  "items_text": "2× Empanadas de Carne\n1× Coca-Cola",
  "total": 15.50,
  "order_type": "pickup"
}
```

### **What Happens (Complete Flow)**:

1. **✅ Sends WhatsApp message** to customer
2. **✅ Calls agent webhook 1**: `POST /webhook/orders/status`
   - **Status sent**: `"accept"` (maps to "Confirmado")
   - **Purpose**: Enable order tracking in WhatsApp agent
3. **✅ Calls agent webhook 2**: `POST /webhook/conversations/outbound`
   - **Purpose**: Log conversation context for agent

### **Agent Webhook 1 - Orders Status**:
POST https://whatsapp-multi-restaurant-bot.fly.dev/webhook/orders/status
```json
{
  "phone_number_id": "569247016266969",
  "phone_number": "+1234567890",
  "order_id": "TE-PH-20250101120000",
  "new_status": "accept",  // ← MUST BE "accept" for new orders
  "meta": {
    "restaurant": "Todo Empanadas",
    "total": 15.50,
    "order_type": "pickup"
  }
}
```

### **Agent Webhook 2 - Conversations Outbound**:
POST https://whatsapp-multi-restaurant-bot.fly.dev/webhook/conversations/outbound
```json
{
  "phone_number_id": "569247016266969",
  "phone_number": "+1234567890",
  "message": "✅ ¡Gracias por tu pedido en *Todo Empanadas*! \n🧾 Confirmación: *#TE-PH-20250101120000*\n🛍️ Para recoger\n\n*Resumen:* 2× Empanadas de Carne\n1× Coca-Cola\n\n💵 Total: *$15.50*\n\n🙌 ¡Gracias por tu preferencia!",
  "purpose": "confirmation_sent",
  "meta": {
    "order_id": "TE-PH-20250101120000",
    "restaurant": "Todo Empanadas"
  }
}
```

---

## 2. Order Status Update Endpoint

### **Endpoint**: `POST /send-order-status-change`

### **Purpose**: Update order status (ready, sent, delivered, etc.)

### **Request Body**:
```json
{
  "to_phone_number": "+1234567890",
  "restaurant_name": "Todo Empanadas",
  "order_id": "TE-PH-20250101120000",
  "new_status": "ready"
}
```

### **What Happens (Complete Flow)**:

1. **✅ Sends WhatsApp message** to customer with status update
2. **✅ Calls agent webhook 1**: `POST /webhook/orders/status`
   - **Status sent**: The status you specify (e.g., `"ready"`)
   - **Purpose**: Update order tracking in WhatsApp agent
3. **✅ Calls agent webhook 2**: `POST /webhook/conversations/outbound`
   - **Purpose**: Log status update for agent context

### **Agent Webhook 1 - Orders Status**:
POST https://whatsapp-multi-restaurant-bot.fly.dev/webhook/orders/status
```json
{
  "phone_number_id": "569247016266969",
  "phone_number": "+1234567890",
  "order_id": "TE-PH-20250101120000",
  "new_status": "ready",  // ← Use the status you want to set
  "meta": {
    "restaurant": "Todo Empanadas"
  }
}
```

### **Agent Webhook 2 - Conversations Outbound**:
```json
POST https://whatsapp-multi-restaurant-bot.fly.dev/webhook/conversations/outbound
{
  "phone_number_id": "569247016266969",
  "phone_number": "+1234567890",
  "message": "📋 *Nuevo Estado de Pedido*\n\n🏪 Restaurante: Todo Empanadas\n🧾 ID de Pedido: #TE-PH-20250101120000\n🔄 *Nuevo Estado: Listo*\n\n🤖 Este es un mensaje automático; 🔐 por favor, no compartas datos sensibles.",
  "purpose": "order_status_sent",
  "meta": {
    "order_id": "TE-PH-20250101120000",
    "restaurant": "Todo Empanadas",
    "new_status": "ready"  // ← English status for reference
  }
}
```

---

## 3. Order Cancellation

### **Endpoint**: `POST /send-order-status-change`

### **Purpose**: Cancel an existing order

### **Request Body**:
```json
{
  "to_phone_number": "+1234567890",
  "restaurant_name": "Todo Empanadas",
  "order_id": "TE-PH-20250101120000",
  "new_status": "cancelled"
}
```

### **What Happens (Complete Flow)**:

1. **✅ Sends WhatsApp message** to customer about cancellation
2. **✅ Calls agent webhook 1**: `POST /webhook/orders/status`
   - **Status sent**: `"cancelled"`
   - **Purpose**: Mark order as cancelled in WhatsApp agent
3. **✅ Calls agent webhook 2**: `POST /webhook/conversations/outbound`
   - **Purpose**: Log cancellation for agent context

### **Agent Webhook 1 - Orders Status**:
POST https://whatsapp-multi-restaurant-bot.fly.dev/webhook/orders/status
```json
{
  "phone_number_id": "569247016266969",
  "phone_number": "+1234567890",
  "order_id": "TE-PH-20250101120000",
  "new_status": "cancelled",  // ← MUST BE "cancelled" for cancellations
  "meta": {
    "restaurant": "Todo Empanadas"
  }
}
```

### **Agent Webhook 2 - Conversations Outbound**:
POST https://whatsapp-multi-restaurant-bot.fly.dev/webhook/conversations/outbound
```json
{
  "phone_number_id": "569247016266969",
  "phone_number": "+1234567890",
  "message": "📋 *Nuevo Estado de Pedido*\n\n🏪 Restaurante: Todo Empanadas\n🧾 ID de Pedido: #TE-PH-20250101120000\n🔄 *Nuevo Estado: Cancelado*\n\n🤖 Este es un mensaje automático; 🔐 por favor, no compartas datos sensibles.",
  "purpose": "order_cancellation",
  "meta": {
    "order_id": "TE-PH-20250101120000",
    "restaurant": "Todo Empanadas",
    "new_status": "cancelled"  // ← English status for reference
  }
}
```

---

## Status Values Reference

### **Valid Status Values for WhatsApp Agent**

| Status | When to Use | Description | Spanish Display |
|--------|-------------|-------------|-----------------|
| `"accept"` | **Order Creation** | New order confirmed | `"Confirmado"` |
| `"deny"` | Order Rejection | Restaurant declined order | `"Rechazado"` |
| `"ready"` | **Order Ready** | Kitchen completed order | `"Listo"` |
| `"sent"` | **Order Sent** | Out for delivery | `"Enviado"` |
| `"delivered"` | **Order Delivered** | Customer received | `"Entregado"` |
| `"cancelled"` | **Order Cancellation** | Order cancelled | `"Cancelado"` |

### **Critical Status Values**

#### **Order Creation**: 
- **Must send**: `"accept"`
- **Purpose**: Enable order tracking in WhatsApp agent
- **Result**: Customer can check status and cancel orders

#### **Order Cancellation**:
- **Must send**: `"cancelled"`
- **Purpose**: Mark order as cancelled in agent system
- **Result**: Order properly marked as cancelled

#### **Status Updates**:
- **Use**: `"ready"`, `"sent"`, `"delivered"`, `"deny"`
- **Purpose**: Update order progress
- **Result**: Agent and customer see current status

---

## Complete Integration Flow

### **1. Order Creation Flow**
```mermaid
graph TD
    A[Order Created in Wansoft] --> B[Call /send-confirmed-order-manual]
    B --> C[Send WhatsApp to Customer]
    B --> D[POST /webhook/orders/status with status='accept']
    B --> E[POST /webhook/conversations/outbound]
    E --> F[WhatsApp Agent Knows About Order]
    F --> G[Customer Can Check Status]
    F --> H[Customer Can Cancel Order]
```

### **2. Order Status Update Flow**
```mermaid
graph TD
    A[Status Changed in Wansoft] --> B[Call /send-order-status-change]
    B --> C[Send WhatsApp to Customer]
    B --> D[POST /webhook/orders/status with new_status]
    B --> E[POST /webhook/conversations/outbound]
    E --> F[Agent Sees Status Update]
    F --> G[Customer Sees Status Update]
```

### **3. Order Cancellation Flow**
```mermaid
graph TD
    A[Order Cancelled in Wansoft] --> B[Call /send-order-status-change]
    B --> C[Send WhatsApp to Customer]
    B --> D[POST /webhook/orders/status with status='cancelled']
    B --> E[POST /webhook/conversations/outbound]
    E --> F[Agent Marks Order as Cancelled]
    F --> G[Customer Sees Cancellation Notice]
```

---

## Testing Checklist

### **Order Creation Test**
- [ ] Call `/send-confirmed-order-manual`
- [ ] Check logs for both webhook calls
- [ ] Verify customer received WhatsApp message
- [ ] Test agent: "¿Cómo va mi orden?" (should work)
- [ ] Test agent: "Quiero cancelar mi pedido" (should work)

### **Status Update Test**
- [ ] Call `/send-order-status-change` with `"ready"`
- [ ] Check logs for both webhook calls
- [ ] Verify customer received status update
- [ ] Test agent order tracking

### **Order Cancellation Test**
- [ ] Call `/send-order-status-change` with `"cancelled"`
- [ ] Check logs for both webhook calls
- [ ] Verify customer received cancellation notice
- [ ] Test agent: order should show as cancelled

---

## Error Handling

### **Common Issues**:
1. **Agent calls failing**: Check `AGENT_BASE_URL` configuration
2. **Missing order context**: Ensure both webhooks are called
3. **Wrong status values**: Use exact status values from the table above
4. **Template issues**: Verify template names in WhatsApp Manager

### **Debug Steps**:
1. **Enable logging**: `AGENT_LOGGING_ENABLED=true`
2. **Check webhook responses** in logs
3. **Verify status values** match exactly
4. **Test individual webhooks** with curl/Postman

---

## Summary

**For Order Creation**: Always send `"accept"` status
**For Order Cancellation**: Always send `"cancelled"` status  
**For Status Updates**: Use `"ready"`, `"sent"`, `"delivered"` as appropriate

The WhatsApp agent **MUST receive these exact English status values** to properly track and manage orders. The system automatically converts them to Spanish display text for customer messages while maintaining technical compatibility for the agent system.
