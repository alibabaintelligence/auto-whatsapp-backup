#!/usr/bin/env python3
"""
Test script for phone_utils.py

Demonstrates the sophisticated phone number normalization capabilities
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from main.phone_utils import normalize_phone_number, get_phone_info


def test_phone_normalization():
    """Test various phone number formats and normalization."""
    
    print("🧪 Testing Phone Number Normalization")
    print("=" * 50)
    
    # Test cases with REAL Mexican phone numbers
    test_phones = [
        # Mexican numbers - various formats
        ("+52 834 287 0544", "Real Mexican mobile with spaces"),
        ("52 834 287 0544", "With country code, no +"),
        ("52-834-287-0544", "With country code and dashes"),
        ("(52) 834 287 0544", "With country code and parentheses"),
        ("528342870544", "Compact format"),
        (528342870544, "Integer format"),
        ("834 287 0544", "Mexican mobile (assumes +52)"),
        ("811 605 6082", "Another Mexican mobile"),
        
        # Legacy Mexican numbers with "1" after country code
        ("+52 1 834 287 0544", "Legacy with '1' after country code"),
        ("52 1 834 287 0544", "Legacy with '1' after country code, no +"),
        
        # International numbers
        ("+1 650-253-0000", "US Google HQ"),
        ("1 650 253 0000", "US with country code"),
        ("+44 20 7031 3000", "UK London number"),
        ("44 20 7031 3000", "UK with country code"),
        
        # Edge cases
        ("", "Empty string"),
        ("invalid", "Invalid format"),
        ("123", "Too short"),
    ]
    
    results = []
    
    for phone, description in test_phones:
        try:
            normalized = normalize_phone_number(phone)
            status = "✅" if normalized else "❌"
            normalized_str = str(normalized) if normalized else "None"
            
            print(f"{status} {description:35} | Input: {str(phone):20} | Output: {normalized_str}")
            
            results.append({
                "input": phone,
                "description": description,
                "normalized": normalized,
                "success": bool(normalized)
            })
            
        except Exception as e:
            print(f"💥 {description:35} | Input: {str(phone):20} | ERROR: {e}")
            results.append({
                "input": phone,
                "description": description,
                "normalized": None,
                "success": False,
                "error": str(e)
            })
    
    # Summary
    print("\n" + "=" * 50)
    successful = sum(1 for r in results if r["success"])
    total = len(results)
    print(f"📊 Results: {successful}/{total} phone numbers successfully normalized")
    
    return results


def test_phone_info():
    """Test the get_phone_info function for detailed analysis."""
    
    print("\n🔍 Testing Phone Number Information")
    print("=" * 50)
    
    test_numbers = [
        "+52 834 287 0544",
        "+1 650-253-0000",
        "528342870544"
    ]
    
    for phone in test_numbers:
        try:
            info = get_phone_info(phone)
            print(f"\n📱 Phone: {phone}")
            print(f"   Valid: {info.get('is_valid', False)}")
            if info.get('is_valid'):
                print(f"   E.164: {info.get('normalized_e164', 'N/A')}")
                print(f"   National: {info.get('national', 'N/A')}")
                print(f"   Country Code: {info.get('country_code', 'N/A')}")
                print(f"   Region: {info.get('region', 'N/A')}")
            else:
                print(f"   Error: {info.get('error', 'Unknown error')}")
        except Exception as e:
            print(f"💥 Error analyzing {phone}: {e}")


def test_integration_scenarios():
    """Test real-world integration scenarios."""
    
    print("\n🚀 Testing Integration Scenarios")
    print("=" * 50)
    
    scenarios = [
        {
            "name": "Wansoft Integration (no +)",
            "input": "528342870544",
            "expected_format": "E.164 with +",
            "description": "Wansoft sends numbers without +, we need E.164 for WhatsApp"
        },
        {
            "name": "AWS Integration (integer)",
            "input": 528342870544,
            "expected_format": "E.164 with +", 
            "description": "AWS might send integers, we need E.164 strings"
        },
        {
            "name": "Legacy Mexican System",
            "input": "+52 1 834 287 0544",
            "expected_format": "E.164 without 1",
            "description": "Old Mexican systems add '1' after country code"
        },
        {
            "name": "International Customer",
            "input": "+1 650-253-0000",
            "expected_format": "E.164 with +",
            "description": "US customer number should work seamlessly"
        }
    ]
    
    for scenario in scenarios:
        try:
            normalized = normalize_phone_number(scenario["input"])
            success = bool(normalized)
            status = "✅" if success else "❌"
            
            print(f"{status} {scenario['name']}")
            print(f"   Input: {scenario['input']}")
            print(f"   Output: {normalized}")
            print(f"   Expected: {scenario['expected_format']}")
            print(f"   Description: {scenario['description']}")
            print()
            
        except Exception as e:
            print(f"💥 {scenario['name']}: {e}\n")


if __name__ == "__main__":
    print("🎯 Phone Utilities Test Suite")
    print("Testing sophisticated phone number normalization for WhatsApp integration")
    print()
    
    # Run all tests
    test_phone_normalization()
    test_phone_info() 
    test_integration_scenarios()
    
    print("\n🎉 Test suite completed!")
    print("\n💡 Key Benefits:")
    print("   • Handles multiple input formats seamlessly")
    print("   • Legacy Mexican number support")
    print("   • International number compatibility")
    print("   • Consistent E.164 output for WhatsApp")
    print("   • Robust error handling")
