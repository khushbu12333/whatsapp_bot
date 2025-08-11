from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime, timedelta
import pywhatkit
import threading
import time
import logging

app = Flask(__name__)
CORS(app)  # Enable CORS for frontend

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Message storage
message_queue = []
scheduled_messages = {}

@app.route('/', methods=['GET'])
def home():
    return jsonify({
        "status": "WhatsApp Bot Backend",
        "endpoints": {
            "POST /api/schedule-message": "Schedule new message",
            "GET /api/queue": "View message queue",
            "DELETE /api/queue/<id>": "Delete scheduled message",
            "GET /api/health": "Health check"
        }
    })

@app.route('/api/schedule-message', methods=['POST'])
def schedule_message():
    """Schedule a WhatsApp message - MUST be POST method"""
    try:
        # Get JSON data from request
        data = request.get_json()
        
        if not data:
            return jsonify({"success": False, "message": "No JSON data provided"}), 400
        
        # Extract data
        mobile = data.get('mobile')
        message = data.get('message')
        hour = data.get('hour')
        minute = data.get('minute')
        
        # Validation
        if not all([mobile, message, hour is not None, minute is not None]):
            return jsonify({"success": False, "message": "Missing required fields"}), 400
        
        # Validate mobile format
        if not mobile.startswith('+') or len(mobile) < 11:
            return jsonify({"success": False, "message": "Invalid mobile number format"}), 400
        
        # Validate time
        try:
            hour = int(hour)
            minute = int(minute)
            if not (0 <= hour <= 23) or not (0 <= minute <= 59):
                return jsonify({"success": False, "message": "Invalid time format"}), 400
        except ValueError:
            return jsonify({"success": False, "message": "Hour and minute must be numbers"}), 400
        
        # Calculate scheduled time
        now = datetime.now()
        scheduled_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        
        # If time is in the past, schedule for tomorrow
        if scheduled_time <= now:
            scheduled_time += timedelta(days=1)
        
        # Calculate wait time
        wait_seconds = int((scheduled_time - now).total_seconds())
        
        # IMPORTANT: Add buffer time for WhatsApp Web to load (minimum 15 seconds)
        min_wait_time = 15  # seconds
        if wait_seconds < min_wait_time:
            scheduled_time = now + timedelta(seconds=min_wait_time)
            wait_seconds = min_wait_time
            hour = scheduled_time.hour
            minute = scheduled_time.minute
        
        # Create message record
        message_id = f"msg_{int(time.time())}_{len(message_queue) + 1}"
        message_record = {
            "id": message_id,
            "mobile": mobile,
            "message": message,
            "scheduled_time": scheduled_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "queued",
            "created_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "wait_seconds": wait_seconds
        }
        
        # Store message
        message_queue.append(message_record)
        scheduled_messages[message_id] = message_record
        
        # Schedule the message in background
        def send_later():
            try:
                logger.info(f"Waiting {wait_seconds} seconds before sending message {message_id}")
                time.sleep(wait_seconds)
                
                logger.info(f"Sending message {message_id} to {mobile}")
                message_record["status"] = "sending"
                
                # Send via pywhatkit with proper timing
                # pywhatkit needs the actual time when it will send, not current time
                send_time = datetime.now() + timedelta(seconds=10)  # Give 10 seconds for pywhatkit to prepare
                send_hour = send_time.hour
                send_minute = send_time.minute
                
                logger.info(f"Using pywhatkit.sendwhatmsg({mobile}, message, {send_hour}, {send_minute})")
                
                # Send message - pywhatkit will handle opening WhatsApp Web
                pywhatkit.sendwhatmsg(mobile, message, send_hour, send_minute, wait_time=10, tab_close=True)
                
                message_record["status"] = "sent"
                message_record["sent_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                logger.info(f"Message {message_id} sent successfully")
                
            except Exception as e:
                message_record["status"] = "failed"
                message_record["error"] = str(e)
                logger.error(f"Failed to send message {message_id}: {e}")
        
        # Start background thread
        thread = threading.Thread(target=send_later, daemon=True)
        thread.start()
        
        logger.info(f"Message scheduled: {message_id} for {scheduled_time}")
        
        return jsonify({
            "success": True,
            "message": f"Message scheduled successfully! WhatsApp will open in {wait_seconds} seconds.",
            "message_id": message_id,
            "mobile": mobile,
            "text": message,
            "scheduled_time": scheduled_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "queued",
            "wait_seconds": wait_seconds,
            "wait_time_readable": f"{wait_seconds // 60} minutes {wait_seconds % 60} seconds"
        }), 200
        
    except Exception as e:
        logger.error(f"Error scheduling message: {e}")
        return jsonify({"success": False, "message": f"Internal server error: {str(e)}"}), 500

@app.route('/api/queue', methods=['GET'])
def get_queue():
    """Get message queue status"""
    return jsonify({
        "status": "success",
        "total_messages": len(message_queue),
        "queue": message_queue
    }), 200

@app.route('/api/queue/<message_id>', methods=['DELETE'])
def delete_message(message_id):
    """Delete a scheduled message from queue"""
    try:
        # Find message in queue
        message_found = False
        for i, msg in enumerate(message_queue):
            if msg["id"] == message_id:
                # Only allow deletion of queued messages
                if msg["status"] in ["queued", "pending"]:
                    message_queue.pop(i)
                    if message_id in scheduled_messages:
                        del scheduled_messages[message_id]
                    message_found = True
                    logger.info(f"Message {message_id} deleted from queue")
                    break
                else:
                    return jsonify({
                        "success": False, 
                        "message": f"Cannot delete message with status: {msg['status']}"
                    }), 400
        
        if not message_found:
            return jsonify({"success": False, "message": "Message not found"}), 404
        
        return jsonify({
            "success": True,
            "message": "Message deleted successfully"
        }), 200
        
    except Exception as e:
        logger.error(f"Error deleting message {message_id}: {e}")
        return jsonify({"success": False, "message": f"Error: {str(e)}"}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "success": True,
        "status": "healthy",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_messages": len(message_queue),
        "queued": len([m for m in message_queue if m["status"] == "queued"]),
        "sent": len([m for m in message_queue if m["status"] == "sent"]),
        "failed": len([m for m in message_queue if m["status"] == "failed"])
    }), 200

if __name__ == '__main__':
    print("🚀 Starting WhatsApp Scheduler Backend...")
    print("📋 Features:")
    print("  ✅ Fixed WhatsApp Web timing issues")
    print("  ✅ Message queue tracking with delete functionality")
    print("  ✅ WhatsApp integration with pywhatkit")
    print("  ✅ Real-time status updates")
    print("  ✅ Proper error handling and logging")
    print("📍 Endpoints:")
    print("  🏠 Home: http://localhost:5000/")
    print("  💬 Schedule Message: POST http://localhost:5000/api/schedule-message")
    print("  📊 Queue Status: http://localhost:5000/api/queue")
    print("  🗑️ Delete Message: DELETE http://localhost:5000/api/queue/<id>")
    print("  💚 Health: http://localhost:5000/api/health")
    print("⚠️  Important Notes:")
    print("  📱 Make sure WhatsApp Web is logged in on your browser")
    print("  🕐 Messages need minimum 15 seconds delay for WhatsApp Web to load")
    print("  🌐 Backend running on: http://localhost:5000")
    print("=" * 60)
    
    logger.info("🚀 WhatsApp Bot Backend Started Successfully!")
    app.run(debug=True, host='0.0.0.0', port=5000)