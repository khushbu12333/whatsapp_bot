export default async function handler(req, res) {
    if (req.method === 'POST') {
      const { mobile, message, hour, minute } = req.body;
      
      // Call your Python script here
      // exec('python your_script.py', callback)
      
      res.json({ success: true });
    }
  }

  const response = await fetch('/api/schedule', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(formData)
  });