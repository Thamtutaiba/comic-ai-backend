#!/usr/bin/env python3
"""Test the specific fixes suggested by ChatGPT."""

import requests
import json
import sys
import os
sys.path.append('pc-backend')

BASE_URL = "http://192.168.1.4:8888"

def test_android_path_fail_fast():
    """Test that Android paths fail immediately at job creation (not during processing)."""
    print("📱 Testing Android Path Fail-Fast")
    print("=" * 50)
    
    # Test data with Android path
    android_job_data = {
        "comic_folders": ["/storage/emulated/0/Download/HENT COMIC/test"],
        "processing_options": {
            "analysis_depth": "basic",
            "language": "en",
            "include_nsfw": False,
            "max_characters": 10
        },
        "idempotency_key": f"android-fail-fast-test",
        "priority": 5
    }
    
    print("🧪 Submitting job with Android path...")
    print(f"📁 Path: {android_job_data['comic_folders'][0]}")
    
    try:
        # This should fail immediately with 400 Bad Request
        response = requests.post(
            f"{BASE_URL}/api/jobs",
            json=android_job_data,
            headers={
                "Authorization": "Bearer test-token",  # Mock token for test
                "Content-Type": "application/json"
            }
        )
        
        print(f"📊 Response Status: {response.status_code}")
        
        if response.status_code == 400:
            error_data = response.json()
            print("✅ Android path rejected immediately (fail-fast working!)")
            print(f"🚫 Error Code: {error_data.get('detail', {}).get('error_code', 'Unknown')}")
            print(f"💬 Message: {error_data.get('detail', {}).get('message', 'Unknown')}")
            
            recovery_actions = error_data.get('detail', {}).get('recovery_actions', [])
            if recovery_actions:
                print("🔧 Recovery Actions:")
                for action in recovery_actions:
                    print(f"   - {action}")
            
            return True
        else:
            print(f"❌ Expected 400 Bad Request, got {response.status_code}")
            print(f"📄 Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Request failed: {e}")
        return False

def test_pc_path_job_creation():
    """Test that PC paths still work for job creation."""
    print("\n💻 Testing PC Path Job Creation")
    print("=" * 30)
    
    # Test data with PC path
    pc_job_data = {
        "comic_folders": ["C:/Test/Comic/Path"],
        "processing_options": {
            "analysis_depth": "basic",
            "language": "en",
            "include_nsfw": False,
            "max_characters": 10
        },
        "idempotency_key": f"pc-path-test",
        "priority": 5
    }
    
    print("🧪 Submitting job with PC path...")
    print(f"📁 Path: {pc_job_data['comic_folders'][0]}")
    
    try:
        response = requests.post(
            f"{BASE_URL}/api/jobs",
            json=pc_job_data,
            headers={
                "Authorization": "Bearer test-token",
                "Content-Type": "application/json"
            }
        )
        
        print(f"📊 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            job_data = response.json()
            print("✅ PC path job created successfully")
            print(f"🆔 Job ID: {job_data.get('job_id', 'Unknown')}")
            print(f"📊 Status: {job_data.get('status', 'Unknown')}")
            return job_data.get('job_id')
        else:
            print(f"❌ Expected 200 OK, got {response.status_code}")
            print(f"📄 Response: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Request failed: {e}")
        return None

def test_job_status_check(job_id):
    """Test job status endpoint to see if worker claims the job."""
    if not job_id:
        return
        
    print(f"\n🔍 Testing Job Status Check")
    print("=" * 30)
    
    try:
        response = requests.get(
            f"{BASE_URL}/api/test/job-status/{job_id}",
            headers={"Authorization": "Bearer test-token"}
        )
        
        print(f"📊 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            job_data = response.json()
            if job_data.get('success'):
                print("✅ Job status retrieved successfully")
                print(f"📊 Status: {job_data.get('status', 'Unknown')}")
                print(f"📈 Progress: {job_data.get('progress', 0)}%")
                print(f"👷 Claimed by: {job_data.get('claimed_by', 'None')}")
                print(f"🕐 Started at: {job_data.get('started_at', 'None')}")
                
                if job_data.get('error_message'):
                    print(f"❌ Error: {job_data.get('error_message')}")
                    print(f"🏷️ Category: {job_data.get('error_category', 'Unknown')}")
                
                return job_data
            else:
                print(f"❌ Job status error: {job_data.get('error', 'Unknown')}")
        else:
            print(f"❌ Status check failed: {response.status_code}")
            print(f"📄 Response: {response.text}")
            
    except Exception as e:
        print(f"❌ Status check failed: {e}")
    
    return None

def main():
    """Run all ChatGPT suggested tests."""
    print("🤖 Testing ChatGPT Suggested Fixes")
    print("=" * 60)
    
    # Test 1: Android path fail-fast
    android_test_passed = test_android_path_fail_fast()
    
    # Test 2: PC path job creation
    job_id = test_pc_path_job_creation()
    
    # Test 3: Job status check
    job_status = test_job_status_check(job_id)
    
    # Summary
    print(f"\n📊 Test Summary")
    print("=" * 20)
    print(f"✅ Android fail-fast: {'PASS' if android_test_passed else 'FAIL'}")
    print(f"✅ PC job creation: {'PASS' if job_id else 'FAIL'}")
    print(f"✅ Job status check: {'PASS' if job_status else 'FAIL'}")
    
    if android_test_passed:
        print(f"\n🎯 ChatGPT Fix #1: Android paths now fail immediately (no more queued 0%)")
    
    if job_id and job_status:
        status = job_status.get('status', 'unknown')
        claimed_by = job_status.get('claimed_by')
        
        if status == 'queued' and not claimed_by:
            print(f"\n⚠️  Job still queued without worker claim - need to check worker startup")
        elif status == 'processing' or claimed_by:
            print(f"\n✅ Worker is claiming jobs - processing pipeline working")
        elif status == 'failed':
            print(f"\n✅ Job failed properly (expected for non-existent PC path)")

if __name__ == "__main__":
    main()