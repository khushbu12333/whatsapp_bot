# test_api.py - Test script to demonstrate the API
import requests
import json
from datetime import datetime

# API endpoint
BASE_URL = "http://localhost:5000"

def test_schedule_message():
    """Test scheduling a WhatsApp message"""
    
    # Get current time + 2 minutes for testing
    now = datetime.now()
    test_hour = now.hour
    test_minute = now.minute + 2
    
    # Handle minute overflow
    if test_minute >= 60:
        test_minute -= 60
        test_hour += 1
    if test_hour >= 24:
        test_hour = 0
    
    # Test data
    test_data = {
        "mobile": "+919324371038",  # Your number
        "message": "Hi! This is a test message from the WhatsApp Bot API! 🤖 Testing the integration.",
        "hour": test_hour,
        "minute": test_minute
    }
    
    print("🧪 Testing WhatsApp Message Scheduling...")
    print(f"📱 Mobile: {test_data['mobile']}")
    print(f"💬 Message: {test_data['message']}")
    print(f"⏰ Scheduled Time: {test_hour:02d}:{test_minute:02d}")
    print("-" * 50)
    
    try:
        # Send POST request
        response = requests.post(
            f"{BASE_URL}/api/schedule-message",
            json=test_data,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✅ SUCCESS!")
            print(f"🆔 Message ID: {result.get('message_id')}")
            print(f"⏳ Wait Time: {result.get('wait_time_readable')}")
            print(f"📅 Scheduled: {result.get('scheduled_time')}")
            print(f"📝 Status: {result.get('status')}")
            
            # Check queue status
            print("\n📊 Checking queue status...")
            queue_response = requests.get(f"{BASE_URL}/api/queue")
            if queue_response.status_code == 200:
                queue_data = queue_response.json()
                print(f"📋 Total messages in queue: {queue_data.get('total_messages')}")
                if queue_data.get('messages'):
                    latest = queue_data['messages'][-1]
                    print(f"🆔 Latest message ID: {latest.get('id')}")
                    print(f"📱 Mobile: {latest.get('mobile')}")
                    print(f"📝 Status: {latest.get('status')}")
        else:
            print(f"❌ ERROR: {response.status_code}")
            print(f"📝 Response: {response.text}")
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection Error!")
        print("🚨 Make sure your Flask backend is running on http://localhost:5000")
    except Exception as e:
        print(f"❌ Unexpected Error: {str(e)}")

def check_api_health():
    """Check if the API is healthy"""
    try:
        response = requests.get(f"{BASE_URL}/api/health")
        if response.status_code == 200:
            health_data = response.json()
            print("💚 API Health Check:")
            print(f"📝 Status: {health_data.get('status')}")
            print(f"📊 Total Messages Processed: {health_data.get('total_messages_processed')}")
            print(f"🔄 Active Messages: {health_data.get('active_messages')}")
        else:
            print(f"❌ Health check failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Health check error: {str(e)}")

if __name__ == "__main__":
    print("🧪 WhatsApp Bot API Test Suite")
    print("=" * 50)
    
    # Check API health first
    check_api_health()
    print()
    
    # Test message scheduling
    test_schedule_message()
    
    print("\n" + "=" * 50)
    print("🔍 Check your Flask backend logs to see detailed logging!")
    print("📝 Logs are also saved to 'whatsapp_bot.log' file")
    print("🌐 Visit http://localhost:5000/api/queue to see message queue")