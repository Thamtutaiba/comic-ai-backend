// Test script để kiểm tra API pairing
const testPairingAPI = async () => {
  try {
    console.log('Testing pairing API...');
    
    const response = await fetch('http://192.168.2.45:8888/api/pair', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        device_id: 'test_mobile_device_123',
        device_name: 'ComicReaderApp',
        app_version: '1.0.0',
      }),
    });

    console.log('Response status:', response.status);
    console.log('Response ok:', response.ok);

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    console.log('Response data:', JSON.stringify(data, null, 2));
    
    // Test parsing logic
    const pairingCode = data.pairingCode || data.pairing_code;
    const expiresAt = data.expiresAt || data.expires_at;
    
    console.log('Extracted pairing code:', pairingCode);
    console.log('Extracted expires at:', expiresAt);
    
    return {
      backendId: 'test_backend',
      pairingCode: pairingCode,
      qrCodeData: `192.168.2.45:8888:${pairingCode}`,
      expiresAt: new Date(expiresAt),
    };
    
  } catch (error) {
    console.error('Test failed:', error);
    return null;
  }
};

// Run test
testPairingAPI().then(result => {
  console.log('Final result:', result);
});