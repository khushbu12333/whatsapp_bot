#!/usr/bin/env python3
"""
Flask WhatsApp Bot Backend - Enhanced Version
Handles scheduling and sending WhatsApp messages via pywhatkit
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime, timedelta
import pywhatkit
import threading
import time
import logging
import uuid
import os

app = Flask(__name__)
# Enable CORS for all routes and origins
CORS(app, origins=["http://localhost:3000", "http://localhost:3001"], 
     methods=["GET", "POST", "DELETE", "OPTIONS"],
     allow_headers=["Content-Type", "Authorization"])

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('whatsapp_bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Message storage
scheduled_messages = {}
message_queue = []

def send_whatsapp_message(mobile, message, hour, minute, message_id):
    """
    Send WhatsApp message using pywhatkit with proper error handling and browser automation
    """
    try:
        logger.info(f"Attempting to send message {message_id} to {mobile}")
        
        # Update message status
        if message_id in scheduled_messages:
            scheduled_messages[message_id]['status'] = 'sending'
        
        # Calculate current time and target time
        now = datetime.now()
        current_hour = now.hour
        current_minute = now.minute
        
        # If the time has passed today, it means we should send now
        target_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if target_time < now:
            target_time += timedelta(days=1)
        
        # Check if it's time to send (within 1 minute window)
        time_diff = (target_time - now).total_seconds()
        
        if time_diff <= 60:  # Send now if within 1 minute
            logger.info(f"Sending message immediately using sendwhatmsg_instantly")
            
            # Use instant send method
            pywhatkit.sendwhatmsg_instantly(
                phone_num=mobile,
                message=message,
                wait_time=10,    # Wait 10 seconds for WhatsApp to load
                tab_close=True,  # Close tab after sending
                close_time=2     # Wait 2 seconds before closing
            )
        else:
            logger.info(f"Using scheduled send for {hour:02d}:{minute:02d}")
            
            # Use scheduled send method
            pywhatkit.sendwhatmsg(
                phone_num=mobile,
                message=message,
                time_hour=hour,
                time_min=minute,
                wait_time=15,    # Wait 15 seconds after opening WhatsApp
                tab_close=True,  # Close tab after sending
                close_time=3     # Wait 3 seconds before closing
            )
        
        # Update status to sent
        if message_id in scheduled_messages:
            scheduled_messages[message_id]['status'] = 'sent'
            scheduled_messages[message_id]['sent_at'] = datetime.now().isoformat()
        
        logger.info(f"✅ Message {message_id} sent successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to send message {message_id}: {str(e)}")
        
        # Update status to failed
        if message_id in scheduled_messages:
            scheduled_messages[message_id]['status'] = 'failed'
            scheduled_messages[message_id]['error'] = str(e)
        
        return False

def schedule_message_sender(mobile, message, hour, minute, message_id, delay_seconds):
    """
    Background thread function to send message after delay
    """
    try:
        logger.info(f"Scheduling message {message_id} - waiting {delay_seconds} seconds")
        
        # Wait for the scheduled time
        time.sleep(delay_seconds)
        
        # Send the message
        send_whatsapp_message(mobile, message, hour, minute, message_id)
        
    except Exception as e:
        logger.error(f"Error in background scheduler for {message_id}: {e}")
        if message_id in scheduled_messages:
            scheduled_messages[message_id]['status'] = 'failed'
            scheduled_messages[message_id]['error'] = str(e)

@app.before_request
def handle_preflight():
    """Handle CORS preflight requests"""
    if request.method == "OPTIONS":
        response = jsonify()
        response.headers.add("Access-Control-Allow-Origin", "*")
        response.headers.add("Access-Control-Allow-Headers", "Content-Type,Authorization")
        response.headers.add("Access-Control-Allow-Methods", "GET,PUT,POST,DELETE,OPTIONS")
        return response

@app.after_request
def after_request(response):
    """Add CORS headers to all responses"""
    response.headers.add("Access-Control-Allow-Origin", "*")
    response.headers.add("Access-Control-Allow-Headers", "Content-Type,Authorization")
    response.headers.add("Access-Control-Allow-Methods", "GET,PUT,POST,DELETE,OPTIONS")
    return response

@app.route('/', methods=['GET'])
def home():
    """API documentation"""
    return jsonify({
        "name": "WhatsApp Scheduler API",
        "version": "2.0.0",
        "status": "running",
        "server_time": datetime.now().isoformat(),
        "endpoints": {
            "POST /api/schedule-message": "Schedule new WhatsApp message",
            "GET /api/messages": "Get all scheduled messages",
            "GET /api/messages/<id>": "Get specific message details",
            "DELETE /api/messages/<id>": "Cancel scheduled message",
            "GET /api/health": "Health check",
            "GET /api/stats": "Get statistics"
        },
        "total_messages": len(scheduled_messages)
    }), 200

@app.route('/api/schedule-message', methods=['POST'])
def schedule_message():
    """Schedule a new WhatsApp message"""
    try:
        # Log the incoming request
        logger.info(f"Received schedule request: {request.get_json()}")
        
        # Get and validate JSON data
        data = request.get_json()
        if not data:
            return jsonify({"success": False, "message": "No JSON data provided"}), 400
        
        # Extract required fields
        mobile = data.get('mobile', '').strip()
        message = data.get('message', '').strip()
        hour = data.get('hour')
        minute = data.get('minute')
        
        # Validate required fields
        if not all([mobile, message, hour is not None, minute is not None]):
            missing_fields = []
            if not mobile: missing_fields.append('mobile')
            if not message: missing_fields.append('message')
            if hour is None: missing_fields.append('hour')
            if minute is None: missing_fields.append('minute')
            
            return jsonify({
                "success": False, 
                "message": f"Missing required fields: {', '.join(missing_fields)}"
            }), 400
        
        # Validate and convert time
        try:
            hour = int(hour)
            minute = int(minute)
        except (ValueError, TypeError):
            return jsonify({"success": False, "message": "Hour and minute must be valid numbers"}), 400
        
        # Validate time ranges
        if not (0 <= hour <= 23):
            return jsonify({"success": False, "message": "Hour must be between 0-23"}), 400
        if not (0 <= minute <= 59):
            return jsonify({"success": False, "message": "Minute must be between 0-59"}), 400
        
        # Validate mobile number format
        if not mobile.startswith('+'):
            return jsonify({"success": False, "message": "Mobile number must start with country code (+)"}), 400
        if len(mobile) < 10 or len(mobile) > 15:
            return jsonify({"success": False, "message": "Invalid mobile number length"}), 400
        
        # Calculate scheduled time
        now = datetime.now()
        scheduled_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        
        # If scheduled time is in the past, schedule for tomorrow
        if scheduled_time <= now:
            scheduled_time += timedelta(days=1)
        
        # Calculate delay in seconds
        delay_seconds = int((scheduled_time - now).total_seconds())
        
        # Create unique message ID
        message_id = str(uuid.uuid4())
        
        # Create message record
        message_record = {
            "id": message_id,
            "mobile": mobile,
            "message": message,
            "hour": hour,
            "minute": minute,
            "scheduled_time": scheduled_time.isoformat(),
            "status": "pending",
            "created_at": now.isoformat(),
            "sent_at": None,
            "error": None,
            "delay_seconds": delay_seconds
        }
        
        # Store message
        scheduled_messages[message_id] = message_record
        message_queue.append(message_record)
        
        # Start background thread to send message
        sender_thread = threading.Thread(
            target=schedule_message_sender,
            args=(mobile, message, hour, minute, message_id, delay_seconds),
            daemon=True
        )
        sender_thread.start()
        
        # Log the scheduling
        logger.info(f"📅 Message scheduled: {message_id}")
        logger.info(f"📱 Mobile: {mobile}")
        logger.info(f"⏰ Time: {hour:02d}:{minute:02d}")
        logger.info(f"⏳ Delay: {delay_seconds} seconds ({delay_seconds//60}m {delay_seconds%60}s)")
        
        # Return success response
        return jsonify({
            "success": True,
            "message": "Message scheduled successfully!",
            "message_id": message_id,
            "mobile": mobile,
            "scheduled_time": scheduled_time.strftime("%Y-%m-%d %H:%M:%S"),
            "delay_seconds": delay_seconds,
            "status": "pending"
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Error scheduling message: {str(e)}")
        return jsonify({
            "success": False, 
            "message": f"Internal server error: {str(e)}"
        }), 500

@app.route('/api/messages', methods=['GET'])
def get_all_messages():
    """Get all scheduled messages"""
    try:
        messages = list(scheduled_messages.values())
        messages.sort(key=lambda x: x['created_at'], reverse=True)
        
        return jsonify({
            "success": True,
            "count": len(messages),
            "messages": messages
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting messages: {e}")
        return jsonify({"success": False, "message": str(e)}), 500

@app.route('/api/messages/<message_id>', methods=['GET'])
def get_message(message_id):
    """Get specific message details"""
    try:
        if message_id not in scheduled_messages:
            return jsonify({"success": False, "message": "Message not found"}), 404
        
        return jsonify({
            "success": True,
            "message": scheduled_messages[message_id]
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting message {message_id}: {e}")
        return jsonify({"success": False, "message": str(e)}), 500

@app.route('/api/messages/<message_id>', methods=['DELETE'])
def cancel_message(message_id):
    """Cancel a scheduled message"""
    try:
        if message_id not in scheduled_messages:
            return jsonify({"success": False, "message": "Message not found"}), 404
        
        message_data = scheduled_messages[message_id]
        
        if message_data['status'] in ['sent', 'sending']:
            return jsonify({
                "success": False, 
                "message": "Cannot cancel message that is already sent or being sent"
            }), 400
        
        # Remove from storage
        del scheduled_messages[message_id]
        
        # Remove from queue
        global message_queue
        message_queue = [msg for msg in message_queue if msg['id'] != message_id]
        
        logger.info(f"Message cancelled: {message_id}")
        
        return jsonify({
            "success": True,
            "message": "Message cancelled successfully"
        }), 200
        
    except Exception as e:
        logger.error(f"Error cancelling message {message_id}: {e}")
        return jsonify({"success": False, "message": str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "server_info": {
            "python_version": f"{os.sys.version}",
            "flask_running": True,
            "cors_enabled": True
        },
        "total_messages": len(scheduled_messages),
        "pending_messages": len([m for m in scheduled_messages.values() if m['status'] == 'pending']),
        "sent_messages": len([m for m in scheduled_messages.values() if m['status'] == 'sent']),
        "failed_messages": len([m for m in scheduled_messages.values() if m['status'] == 'failed'])
    }), 200

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get detailed statistics"""
    try:
        stats = {
            'total': len(scheduled_messages),
            'pending': 0,
            'sending': 0,
            'sent': 0,
            'failed': 0
        }
        
        for msg in scheduled_messages.values():
            stats[msg['status']] += 1
        
        return jsonify({
            "success": True,
            "stats": stats,
            "recent_messages": list(scheduled_messages.values())[-5:]  # Last 5 messages
        }), 200
        
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        return jsonify({"success": False, "message": str(e)}), 500

# Test endpoint to verify connectivity
@app.route('/api/test', methods=['GET', 'POST'])
def test_endpoint():
    """Simple test endpoint"""
    return jsonify({
        "success": True,
        "message": "Backend is working!",
        "method": request.method,
        "timestamp": datetime.now().isoformat(),
        "headers": dict(request.headers)
    }), 200

@app.errorhandler(404)
def not_found(error):
    return jsonify({"success": False, "message": "Endpoint not found"}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"success": False, "message": "Internal server error"}), 500

if __name__ == '__main__':
    print("=" * 60)
    print("🚀 WhatsApp Scheduler Backend v2.1")
    print("=" * 60)
    print("📋 Features:")
    print("  ✅ Schedule WhatsApp messages")
    print("  ✅ Background message sending")
    print("  ✅ Message status tracking")
    print("  ✅ Error handling & logging")
    print("  ✅ CORS enabled for frontend")
    print("  ✅ Enhanced error debugging")
    print("")
    print("📍 Endpoints:")
    print("  🏠 Home: http://localhost:5000/")
    print("  💬 Schedule: POST http://localhost:5000/api/schedule-message")
    print("  📊 Messages: GET http://localhost:5000/api/messages")
    print("  💚 Health: http://localhost:5000/api/health")
    print("  📈 Stats: http://localhost:5000/api/stats")
    print("  🧪 Test: GET/POST http://localhost:5000/api/test")
    print("")
    print("📝 Logs: whatsapp_bot.log")
    print("🌐 Server: http://localhost:5000")
    print("=" * 60)
    
    logger.info("🚀 WhatsApp Scheduler Backend Started!")
    
    try:
        app.run(debug=True, host='0.0.0.0', port=5000, threaded=True)
    except KeyboardInterrupt:
        logger.info("👋 Server stopped by user")
    except Exception as e:
        logger.error(f"❌ Server error: {e}")