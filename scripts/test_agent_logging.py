#!/usr/bin/env python3
"""
Test script for WhatsApp agent logging integration.

This script tests that automated messages are properly logged to the Todo Empanadas WhatsApp agent
for conversation context awareness.
"""

import asyncio
import httpx
import json
import sys
from typing import Dict, Any


async def test_agent_logging(base_url: str, test_phone: str) -> None:
    """Test the agent logging integration by sending test messages."""
    
    print(f"🧪 Testing WhatsApp agent logging integration")
    print(f"📍 Base URL: {base_url}")
    print(f"📱 Test Phone: {test_phone}")
    print()
    
    # Test 1: Order Status Change
    print("1️⃣ Testing Order Status Change with Agent Logging")
    print("-" * 50)
    
    status_payload = {
        "to_phone_number": test_phone,
        "restaurant_name": "Todo Empanadas Magma Towers",
        "order_id": "TEST-AGENT-001",
        "new_status": "Listo"
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{base_url}/send-order-status-change",
                json=status_payload
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Status change sent successfully!")
                print(f"   Message ID: {result.get('message_id')}")
                print(f"   Status: {result.get('status')}")
                print()
                
                # Check if message was logged to agent
                print("🔍 Checking if message was logged to agent...")
                await check_agent_logs(test_phone, "order_status_update")
                
            else:
                print(f"❌ Status change failed: {response.status_code}")
                print(f"   Response: {response.text}")
                print()
                
    except Exception as e:
        print(f"❌ Error testing status change: {e}")
        print()
    
    # Test 2: Order Confirmation
    print("2️⃣ Testing Order Confirmation with Agent Logging")
    print("-" * 50)
    
    confirmation_payload = {
        "to_phone_number": test_phone,
        "restaurant_name": "Todo Empanadas Magma Towers",
        "order_id": "TEST-AGENT-002",
        "items_text": "1× Combo Test — $50.00\n2× Empanada Test — $30.00",
        "total": 80.0,
        "order_type": "pickup"
    }
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{base_url}/send-confirmed-order-manual",
                json=confirmation_payload
            )
            
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Order confirmation sent successfully!")
                print(f"   Message ID: {result.get('message_id')}")
                print(f"   Status: {result.get('status')}")
                print()
                
                # Check if message was logged to agent
                print("🔍 Checking if message was logged to agent...")
                await check_agent_logs(test_phone, "order_confirmation")
                
            else:
                print(f"❌ Order confirmation failed: {response.status_code}")
                print(f"   Response: {response.text}")
                print()
                
    except Exception as e:
        print(f"❌ Error testing order confirmation: {e}")
        print()
    
    print("🏁 Agent logging integration test completed!")


async def check_agent_logs(phone: str, expected_purpose: str) -> None:
    """Check if messages were logged to the agent."""
    
    agent_url = "https://whatsapp-multi-restaurant-bot.fly.dev/webhook/conversations/outbound"
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Try to check conversation history
            response = await client.get(f"https://whatsapp-multi-restaurant-bot.fly.dev/webhook/conversations/{phone}")
            
            if response.status_code == 200:
                print(f"   ✅ Agent conversation history accessible")
                print(f"   📝 Check agent logs for purpose: {expected_purpose}")
            else:
                print(f"   ⚠️  Agent conversation history not accessible: {response.status_code}")
                print(f"   📝 Manual verification needed - check agent logs for purpose: {expected_purpose}")
                
    except Exception as e:
        print(f"   ⚠️  Could not verify agent logs: {e}")
        print(f"   📝 Manual verification needed - check agent logs for purpose: {expected_purpose}")


def main():
    """Main function to run the test."""
    
    if len(sys.argv) < 3:
        print("Usage: python test_agent_logging.py <base_url> <test_phone>")
        print("Example: python test_agent_logging.py http://127.0.0.1:8000 +15551234567")
        sys.exit(1)
    
    base_url = sys.argv[1].rstrip('/')
    test_phone = sys.argv[2]
    
    # Validate phone number format
    if not test_phone.startswith('+'):
        print("❌ Error: Phone number must be in E.164 format (e.g., +15551234567)")
        sys.exit(1)
    
    print("🚀 Starting WhatsApp Agent Logging Integration Test")
    print("=" * 60)
    print()
    
    asyncio.run(test_agent_logging(base_url, test_phone))


if __name__ == "__main__":
    main()
