'use client';

import React, { useState, useEffect } from 'react';

interface MessageData {
  mobile: string;
  message: string;
  hour: string;
  minute: string;
}

interface StatusMessage {
  message: string;
  type: 'success' | 'error' | 'info';
  show: boolean;
}

interface ScheduledMessage {
  id: string;
  mobile: string;
  message: string;
  scheduled_time: string;
  status: 'pending' | 'sent' | 'failed';
  created_at: string;
}

export default function Home() {
  const [currentTime, setCurrentTime] = useState('');
  const [formData, setFormData] = useState<MessageData>({
    mobile: '',
    message: '',
    hour: '',
    minute: ''
  });
  const [showPreview, setShowPreview] = useState(false);
  const [status, setStatus] = useState<StatusMessage>({ 
    message: '', 
    type: 'info', 
    show: false 
  });
  const [isLoading, setIsLoading] = useState(false);
  const [mounted, setMounted] = useState(false);
  
  // New states for data fetching
  const [scheduledMessages, setScheduledMessages] = useState<ScheduledMessage[]>([]);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [showScheduledMessages, setShowScheduledMessages] = useState(false);
  const [refreshInterval, setRefreshInterval] = useState<NodeJS.Timeout | null>(null);
  const [backendStatus, setBackendStatus] = useState<'unknown' | 'connected' | 'disconnected'>('unknown');

  // Handle mounting and time updates
  useEffect(() => {
    setMounted(true);
    
    const updateTime = () => {
      const now = new Date();
      const timeString = now.toLocaleString('en-IN', {
        hour12: false,
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
      });
      setCurrentTime(timeString);
    };

    updateTime();
    const interval = setInterval(updateTime, 1000);
    return () => clearInterval(interval);
  }, []);

  // Auto-fill current time + 1 minute as default
  useEffect(() => {
    if (!mounted) return;
    
    const now = new Date();
    now.setMinutes(now.getMinutes() + 1);
    setFormData(prev => ({
      ...prev,
      hour: now.getHours().toString(),
      minute: now.getMinutes().toString()
    }));
    
    // Only fetch scheduled messages if user explicitly wants to see them
    // This prevents automatic fetch errors on component mount
  }, [mounted]);

  // Auto-refresh scheduled messages every 30 seconds when visible
  useEffect(() => {
    if (showScheduledMessages) {
      const interval = setInterval(() => {
        fetchScheduledMessages();
      }, 30000);
      setRefreshInterval(interval);
    } else {
      if (refreshInterval) {
        clearInterval(refreshInterval);
        setRefreshInterval(null);
      }
    }

    return () => {
      if (refreshInterval) {
        clearInterval(refreshInterval);
      }
    };
  }, [showScheduledMessages]);

  // Fetch scheduled messages from backend
  const fetchScheduledMessages = async () => {
    setIsLoadingMessages(true);
    
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000';
      const endpoint = `${apiUrl}/api/queue`; // Changed to match your backend
      
      const response = await fetch(endpoint, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
        mode: 'cors'
      });

      if (response.ok) {
        const result = await response.json();
        if (result.status === 'success') {
          // Map backend queue format to frontend format
          const mappedMessages = (result.queue || []).map((msg: any) => ({
            id: msg.id,
            mobile: msg.mobile,
            message: msg.message,
            scheduled_time: msg.scheduled_time,
            status: msg.status === 'queued' ? 'pending' : msg.status, // Map 'queued' to 'pending'
            created_at: msg.created_at
          }));
          setScheduledMessages(mappedMessages);
        } else {
          console.error('Failed to fetch messages:', result.message);
          setScheduledMessages([]);
        }
      } else {
        console.error('Failed to fetch messages:', response.statusText);
        setScheduledMessages([]);
      }
    } catch (error) {
      console.error('Error fetching messages:', error);
      setScheduledMessages([]);
      
      // Show user-friendly error only when they're actively trying to view messages
      if (showScheduledMessages) {
        showStatus(
          'Unable to connect to backend server.\n\n' +
          'Please make sure:\n' +
          '• Backend server is running on http://localhost:5000\n' +
          '• Backend has /api/queue endpoint\n' +
          '• CORS is enabled on backend',
          'error'
        );
      }
    } finally {
      setIsLoadingMessages(false);
    }
  };

  // Delete scheduled message
  const deleteScheduledMessage = async (messageId: string) => {
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000';
      const endpoint = `${apiUrl}/api/queue/${messageId}`;
      
      const response = await fetch(endpoint, {
        method: 'DELETE',
        headers: {
          'Content-Type': 'application/json',
        },
        mode: 'cors'
      });

      if (response.ok) {
        const result = await response.json();
        if (result.success) {
          showStatus('Message deleted successfully!', 'success');
          fetchScheduledMessages(); // Refresh the list
        } else {
          showStatus(`Failed to delete message: ${result.message}`, 'error');
        }
      } else {
        const result = await response.json();
        showStatus(`Failed to delete message: ${result.message || 'Unknown error'}`, 'error');
      }
    } catch (error) {
      console.error('Error deleting message:', error);
      showStatus(
        'Unable to delete message.\n\n' +
        'Please make sure backend server is running and accessible.',
        'error'
      );
    }
  };

  // Handle input changes
  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));

    // Show preview if any field has content
    const newFormData = { ...formData, [name]: value };
    const hasContent = Object.values(newFormData).some(val => 
      typeof val === 'string' && val.trim() !== ''
    );
    setShowPreview(hasContent);
  };

  // Show status message
  const showStatus = (message: string, type: 'success' | 'error' | 'info') => {
    setStatus({ message, type, show: true });
    
    // Auto-hide success messages after 5 seconds
    if (type === 'success') {
      setTimeout(() => {
        setStatus(prev => ({ ...prev, show: false }));
      }, 5000);
    }
  };

  // Validate form data
  const validateForm = (): string | null => {
    const { mobile, message, hour, minute } = formData;

    if (!mobile.trim()) return 'Mobile number is required';
    if (!mobile.match(/^\+\d{10,15}$/)) {
      return 'Please enter a valid mobile number with country code (e.g., +91xxxxxxxxxx)';
    }

    if (!message.trim()) return 'Message is required';
    if (message.trim().length < 1) return 'Message cannot be empty';

    const hourNum = parseInt(hour);
    const minuteNum = parseInt(minute);

    if (isNaN(hourNum) || hourNum < 0 || hourNum > 23) {
      return 'Please enter a valid hour (0-23)';
    }

    if (isNaN(minuteNum) || minuteNum < 0 || minuteNum > 59) {
      return 'Please enter a valid minute (0-59)';
    }

    // Check if scheduled time is at least 1 minute in the future
    const now = new Date();
    const scheduledTime = new Date();
    scheduledTime.setHours(hourNum, minuteNum, 0, 0);
    
    if (scheduledTime <= now) {
      scheduledTime.setDate(scheduledTime.getDate() + 1);
    }

    const timeDiff = scheduledTime.getTime() - now.getTime();
    if (timeDiff < 60000) { // Less than 1 minute
      return 'Please schedule at least 1 minute in the future';
    }

    return null;
  };

  // Check if backend is available
  const checkBackendConnection = async () => {
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000';
      const response = await fetch(`${apiUrl}/api/health`, {
        method: 'GET',
        mode: 'cors',
        signal: AbortSignal.timeout(3000) // 3 second timeout
      });
      const isConnected = response.ok;
      setBackendStatus(isConnected ? 'connected' : 'disconnected');
      return isConnected;
    } catch (error) {
      setBackendStatus('disconnected');
      return false;
    }
  };

  // Check backend status periodically
  useEffect(() => {
    if (mounted) {
      checkBackendConnection();
      const statusInterval = setInterval(checkBackendConnection, 30000); // Check every 30 seconds
      return () => clearInterval(statusInterval);
    }
  }, [mounted]);

  // Handle form submission
  const handleSubmit = async () => {
    // Validate form
    const validationError = validateForm();
    if (validationError) {
      showStatus(validationError, 'error');
      return;
    }

    setIsLoading(true);
    showStatus('Checking backend connection...', 'info');

    // Check if backend is available first
    const isBackendAvailable = await checkBackendConnection();
    
    if (!isBackendAvailable) {
      setIsLoading(false);
      showStatus(
        `⚠️ Backend Not Available\n\n` +
        `The scheduling backend is not currently running.\n\n` +
        `Demo Mode: Your message details are valid:\n` +
        `📱 To: ${formData.mobile}\n` +
        `📅 Time: ${getFormattedScheduledTime()}\n` +
        `💬 Message: ${formData.message.substring(0, 50)}${formData.message.length > 50 ? '...' : ''}\n\n` +
        `To actually schedule messages:\n` +
        `• Start your backend server on http://localhost:5000\n` +
        `• Ensure /api/schedule-message endpoint exists\n` +
        `• Enable CORS on the backend`,
        'error'
      );
      return;
    }

    showStatus('Scheduling message...', 'info');
    const { mobile, message, hour, minute } = formData;

    try {
      console.log('Sending request to backend...');
      
      const requestData = {
        mobile: mobile.trim(),
        message: message.trim(),
        hour: parseInt(hour),
        minute: parseInt(minute)
      };

      console.log('Request data:', requestData);

      // Use environment variable or fallback to localhost
      const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:5000';
      const endpoint = `${apiUrl}/api/schedule-message`;
      
      console.log('API Endpoint:', endpoint);

      // Try to connect to backend with better error handling
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestData),
        mode: 'cors'  // Explicitly enable CORS
      });

      console.log('Response status:', response.status);
      
      const result = await response.json();
      console.log('Response data:', result);

      if (response.ok && result.success) {
        // Success response
        const scheduledTime = new Date(result.scheduled_time).toLocaleString('en-IN', {
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
          hour: '2-digit',
          minute: '2-digit',
          hour12: false
        });

        showStatus(
          `✅ Message scheduled successfully!\n\n` +
          `📅 Scheduled for: ${scheduledTime}\n` +
          `📱 To: ${mobile}\n` +
          `🆔 Message ID: ${result.message_id}\n\n` +
          `WhatsApp will open automatically at the scheduled time!`,
          'success'
        );
        
        // Refresh scheduled messages list only if successfully scheduled
        if (showScheduledMessages) {
          fetchScheduledMessages();
        }
        
        // Reset form after 3 seconds
        setTimeout(() => {
          setFormData({ mobile: '', message: '', hour: '', minute: '' });
          setShowPreview(false);
          setStatus(prev => ({ ...prev, show: false }));
          
          // Re-set default time
          const newTime = new Date();
          newTime.setMinutes(newTime.getMinutes() + 1);
          setFormData(prev => ({
            ...prev,
            hour: newTime.getHours().toString(),
            minute: newTime.getMinutes().toString()
          }));
        }, 3000);
        
      } else {
        // Error response from backend
        showStatus(
          `❌ Failed to schedule message\n\n${result.message || 'Unknown error'}`,
          'error'
        );
      }
      
    } catch (error) {
      console.error('Network error:', error);
      let errorMessage = 'Network error occurred';
      
      if (error instanceof Error) {
        errorMessage = error.message;
      }
      
      showStatus(
        `❌ Connection Error\n\n${errorMessage}\n\n` +
        `Please make sure:\n` +
        `• Backend is running on http://localhost:5000\n` +
        `• CORS is enabled on backend\n` +
        `• Check browser console for details`,
        'error'
      );
    } finally {
      setIsLoading(false);
    }
  };

  // Format scheduled time for preview
  const getFormattedScheduledTime = () => {
    if (!formData.hour || !formData.minute) return '-';
    
    const hour = parseInt(formData.hour);
    const minute = parseInt(formData.minute);
    
    if (isNaN(hour) || isNaN(minute)) return '-';
    
    const now = new Date();
    const scheduledTime = new Date();
    scheduledTime.setHours(hour, minute, 0, 0);
    
    if (scheduledTime <= now) {
      scheduledTime.setDate(scheduledTime.getDate() + 1);
    }
    
    return scheduledTime.toLocaleString('en-IN', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    });
  };

  // Format date for display
  const formatDateTime = (dateString: string) => {
    return new Date(dateString).toLocaleString('en-IN', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    });
  };

  // Get status color class
  const getStatusColor = (status: string) => {
    switch (status) {
      case 'pending': 
      case 'queued': return 'bg-yellow-100 text-yellow-800';
      case 'sending': return 'bg-blue-100 text-blue-800';
      case 'sent': return 'bg-green-100 text-green-800';
      case 'failed': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-600 via-purple-600 to-purple-800 flex items-center justify-center p-5">
      <div className="bg-white/95 backdrop-blur-lg rounded-3xl p-8 w-full max-w-4xl shadow-2xl border border-white/20">
        {/* Header */}
        <div className="text-center mb-8">
          <div className="text-6xl mb-4">💬</div>
          <h1 className="text-3xl font-bold text-black mb-3">WhatsApp Scheduler</h1>
          <p className="text-gray-600">Schedule your WhatsApp messages in advance</p>
        </div>

        {/* Navigation Tabs */}
        <div className="flex gap-4 mb-8">
          <button
            onClick={() => setShowScheduledMessages(false)}
            className={`px-6 py-3 rounded-xl font-medium transition-all duration-300 ${
              !showScheduledMessages 
                ? 'bg-green-500 text-white shadow-lg' 
                : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
            }`}
          >
            📝 Schedule New Message
          </button>
          <button
            onClick={() => {
              setShowScheduledMessages(true);
              fetchScheduledMessages();
            }}
            className={`px-6 py-3 rounded-xl font-medium transition-all duration-300 ${
              showScheduledMessages 
                ? 'bg-green-500 text-white shadow-lg' 
                : 'bg-gray-200 text-gray-700 hover:bg-gray-300'
            }`}
          >
            📋 View Scheduled Messages ({scheduledMessages.length})
          </button>
        </div>

        {!showScheduledMessages ? (
          <div>
            {/* Current Time Display */}
            <div className="bg-green-50 border border-green-200 rounded-xl p-4 mb-8">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-black">
                  <span className="text-xl">🕐</span>
                  <span className="font-medium" suppressHydrationWarning={true}>
                    Current Time: {mounted ? currentTime : 'Loading...'}
                  </span>
                </div>
                {/* Backend Status Indicator */}
                <div className="flex items-center gap-2">
                  <div className={`w-3 h-3 rounded-full ${
                    backendStatus === 'connected' ? 'bg-green-500' : 
                    backendStatus === 'disconnected' ? 'bg-red-500' : 
                    'bg-yellow-500'
                  }`}></div>
                  <span className="text-sm text-gray-600">
                    Backend {backendStatus === 'connected' ? 'Online' : 
                            backendStatus === 'disconnected' ? 'Offline' : 
                            'Checking...'}
                  </span>
                </div>
              </div>
            </div>

            {/* Form */}
            <div className="space-y-6">
              {/* Mobile Number */}
              <div>
                <label className="flex items-center gap-2 text-black font-semibold mb-3">
                  <span className="text-xl">📱</span>
                  Mobile Number
                </label>
                <input
                  type="tel"
                  name="mobile"
                  value={formData.mobile}
                  onChange={handleInputChange}
                  placeholder="+91xxxxxxxxxx"
                  className="w-full p-4 border-2 border-gray-200 rounded-xl text-lg text-black transition-all duration-300 focus:border-green-500 focus:outline-none focus:ring-4 focus:ring-green-100 focus:-translate-y-1"
                  required
                />
                <p className="text-sm text-gray-500 mt-2">Include country code (e.g., +91 for India)</p>
              </div>

              {/* Message */}
              <div>
                <label className="flex items-center gap-2 text-black font-semibold mb-3">
                  <span className="text-xl">💬</span>
                  Message
                </label>
                <textarea
                  name="message"
                  value={formData.message}
                  onChange={handleInputChange}
                  placeholder="Enter your message here..."
                  rows={4}
                  className="w-full p-4 border-2 border-gray-200 rounded-xl text-lg text-black transition-all duration-300 focus:border-green-500 focus:outline-none focus:ring-4 focus:ring-green-100 focus:-translate-y-1 resize-vertical"
                  required
                />
                <p className="text-sm text-gray-500 mt-2">
                  Characters: {formData.message.length}
                </p>
              </div>

              {/* Time Inputs */}
              <div>
                <label className="flex items-center gap-2 text-black font-semibold mb-3">
                  <span className="text-xl">⏰</span>
                  Schedule Time
                </label>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <input
                      type="number"
                      name="hour"
                      value={formData.hour}
                      onChange={handleInputChange}
                      placeholder="Hour (0-23)"
                      min="0"
                      max="23"
                      className="w-full p-4 border-2 border-gray-200 rounded-xl text-lg text-black transition-all duration-300 focus:border-green-500 focus:outline-none focus:ring-4 focus:ring-green-100 focus:-translate-y-1"
                      required
                    />
                    <p className="text-sm text-gray-500 mt-1">24-hour format</p>
                  </div>
                  <div>
                    <input
                      type="number"
                      name="minute"
                      value={formData.minute}
                      onChange={handleInputChange}
                      placeholder="Minute (0-59)"
                      min="0"
                      max="59"
                      className="w-full p-4 border-2 border-gray-200 rounded-xl text-lg text-black transition-all duration-300 focus:border-green-500 focus:outline-none focus:ring-4 focus:ring-green-100 focus:-translate-y-1"
                      required
                    />
                    <p className="text-sm text-gray-500 mt-1">0-59 minutes</p>
                  </div>
                </div>
              </div>

              {/* Preview Section */}
              {showPreview && (
                <div className="bg-green-50 border border-green-200 rounded-xl p-6 animate-in slide-in-from-top duration-300">
                  <h3 className="flex items-center gap-2 text-green-800 font-semibold text-lg mb-4">
                    <span className="text-xl">👀</span>
                    Message Preview
                  </h3>
                  <div className="space-y-3 text-sm">
                    <div className="flex justify-between items-start">
                      <span className="font-medium text-black min-w-[80px]">To:</span>
                      <span className="text-gray-700 text-right flex-1 ml-4 break-all">
                        {formData.mobile || '-'}
                      </span>
                    </div>
                    <div className="flex justify-between items-start">
                      <span className="font-medium text-black min-w-[80px]">When:</span>
                      <span className="text-gray-700 text-right flex-1 ml-4">
                        {getFormattedScheduledTime()}
                      </span>
                    </div>
                    <div className="flex justify-between items-start">
                      <span className="font-medium text-black min-w-[80px]">Message:</span>
                      <span className="text-gray-700 text-right flex-1 ml-4 whitespace-pre-wrap">
                        {formData.message 
                          ? (formData.message.length > 100 
                              ? formData.message.substring(0, 100) + '...' 
                              : formData.message)
                          : '-'
                        }
                      </span>
                    </div>
                  </div>
                </div>
              )}

              {/* Submit Button */}
              <button
                onClick={handleSubmit}
                disabled={isLoading}
                className="w-full bg-gradient-to-r from-green-500 to-green-600 text-white font-bold py-4 px-8 rounded-xl text-lg transition-all duration-300 hover:-translate-y-2 hover:shadow-xl hover:shadow-green-200 active:translate-y-0 disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none"
              >
                <div className="flex items-center justify-center gap-3">
                  {isLoading ? (
                    <>
                      <div className="w-6 h-6 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                      SCHEDULING...
                    </>
                  ) : (
                    <>
                      <span className="text-xl">📤</span>
                      SCHEDULE MESSAGE
                    </>
                  )}
                </div>
              </button>
            </div>
          </div>
        ) : (
          /* Scheduled Messages View */
          <div>
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-2xl font-bold text-black">Scheduled Messages</h2>
              <button
                onClick={fetchScheduledMessages}
                disabled={isLoadingMessages}
                className="px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 transition-colors flex items-center gap-2"
              >
                {isLoadingMessages ? (
                  <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                ) : (
                  <span>🔄</span>
                )}
                Refresh
              </button>
            </div>

            {isLoadingMessages && scheduledMessages.length === 0 ? (
              <div className="text-center py-8">
                <div className="w-8 h-8 border-4 border-gray-300 border-t-blue-500 rounded-full animate-spin mx-auto mb-4"></div>
                <p className="text-gray-600">Loading scheduled messages...</p>
              </div>
            ) : scheduledMessages.length === 0 ? (
              <div className="text-center py-12">
                <div className="text-6xl mb-4">📭</div>
                <h3 className="text-xl font-semibold text-gray-600 mb-2">No Scheduled Messages</h3>
                <p className="text-gray-500">Schedule your first message to see it here!</p>
              </div>
            ) : (
              <div className="space-y-4 max-h-96 overflow-y-auto">
                {scheduledMessages.map((msg) => (
                  <div key={msg.id} className="bg-gray-50 border border-gray-200 rounded-xl p-4">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-3 mb-2">
                          <span className="text-sm font-medium text-gray-600">
                            📱 {msg.mobile}
                          </span>
                          <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(msg.status)}`}>
                            {msg.status.charAt(0).toUpperCase() + msg.status.slice(1)}
                          </span>
                        </div>
                        <p className="text-gray-800 mb-2 break-words">
                          {msg.message.length > 150 
                            ? msg.message.substring(0, 150) + '...' 
                            : msg.message
                          }
                        </p>
                        <div className="flex items-center gap-4 text-xs text-gray-500">
                          <span>⏰ Scheduled: {formatDateTime(msg.scheduled_time)}</span>
                          <span>📅 Created: {formatDateTime(msg.created_at)}</span>
                        </div>
                      </div>
                      {(msg.status === 'pending' || msg.status === 'queued') && (
                        <button
                          onClick={() => deleteScheduledMessage(msg.id)}
                          className="ml-4 px-3 py-1 bg-red-100 text-red-600 rounded-lg hover:bg-red-200 transition-colors text-sm font-medium"
                          type="button"
                        >
                          🗑️ Delete
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Status Message */}
        {status.show && (
          <div className={`mt-6 p-4 rounded-xl font-medium animate-in slide-in-from-bottom duration-300 ${
            status.type === 'success' 
              ? 'bg-green-50 text-green-800 border border-green-200' 
              : status.type === 'error'
              ? 'bg-red-50 text-red-800 border border-red-200'
              : 'bg-blue-50 text-blue-800 border border-blue-200'
          }`}>
            <pre className="whitespace-pre-wrap text-sm font-mono leading-relaxed">
              {status.message}
            </pre>
          </div>
        )}

        {/* Footer */}
        <div className="mt-8 text-center">
          <p className="text-gray-500 text-sm">
            💡 Make sure WhatsApp Web is logged in on your computer
          </p>
        </div>
      </div>
    </div>
  );
}