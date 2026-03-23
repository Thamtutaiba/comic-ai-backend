#!/usr/bin/env python3
"""Check specific job status."""

import requests
import json

def get_token():
    """Get authentication token."""
    pairing_request = {'device_id': 'test-device-debug', 'app_version': '1.0.0'}
    response = requests.post('http://192.168.2.45:8888/api/pair', json=pairing_request, timeout=10)
    pairing_data = response.json()
    pairing_code = pairing_data.get('pairing_code') or pairing_data.get('pairingCode')

    complete_request = {'pairingCode': pairing_code, 'deviceName': 'Debug Client'}
    requests.post('http://192.168.2.45:8888/api/pair/complete', json=complete_request, timeout=10)

    status_request = {'pairingCode': pairing_code}
    response = requests.post('http://192.168.2.45:8888/api/pair/status', json=status_request, timeout=10)
    status_data = response.json()
    return status_data['authToken']['token']

def check_job(job_id):
    """Check specific job status."""
    token = get_token()
    headers = {'Authorization': f'Bearer {token}'}

    print(f'🔍 Checking job {job_id}...')
    try:
        response = requests.get(f'http://192.168.2.45:8888/api/jobs/{job_id}', headers=headers, timeout=10)
        if response.status_code == 200:
            job_data = response.json()
            print(f'✅ Job found:')
            print(f'   Status: {job_data.get("status", "unknown")}')
            print(f'   Progress: {job_data.get("progress", 0)}%')
            print(f'   Created: {job_data.get("created_at", "unknown")}')
            print(f'   Started: {job_data.get("started_at", "null")}')
            print(f'   Completed: {job_data.get("completed_at", "null")}')
            print(f'   Error: {job_data.get("error_message", "none")}')
            print(f'   Comic Folders: {len(job_data.get("comic_folders", []))} folders')
            
            # Check if it's an upload-based job
            folders = job_data.get("comic_folders", [])
            if folders:
                first_folder = folders[0]
                print(f'   First folder path: {first_folder.get("path", "unknown")}')
                print(f'   Upload session ID: {first_folder.get("upload_session_id", "none")}')
        else:
            print(f'❌ Job check failed: {response.status_code} - {response.text}')
    except Exception as e:
        print(f'❌ Error checking job: {e}')

if __name__ == "__main__":
    # Job ID from Android logs
    job_id = 'd1c469ee-aff7-4bfc-8051-7f29731bfc19'
    check_job(job_id)