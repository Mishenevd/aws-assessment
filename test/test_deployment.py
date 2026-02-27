#!/usr/bin/env python3
"""
Automated test script for Unleash Assessment deployment

Tests:
1. Cognito authentication
2. Concurrent /greet calls to both regions
3. Concurrent /dispatch calls to both regions (starts ECS task)
4. ECS task verification: wait for STOPPED and ensure exitCode == 0
5. Region validation and latency measurement
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Optional, Tuple

import boto3
import requests


def region_from_arn(arn: str) -> Optional[str]:
    # arn:aws:ecs:eu-west-1:123456789012:task/...
    try:
        return arn.split(":")[3]
    except Exception:
        return None


class DeploymentTester:
    def __init__(self, user_pool_id: str, client_id: str, username: str, password: str):
        self.user_pool_id = user_pool_id
        self.client_id = client_id
        self.username = username
        self.password = password
        self.cognito_client = boto3.client("cognito-idp", region_name="us-east-1")
        self.id_token: Optional[str] = None

    def authenticate(self) -> bool:
        print("🔐 Authenticating with Cognito...")
        try:
            response = self.cognito_client.initiate_auth(
                ClientId=self.client_id,
                AuthFlow="USER_PASSWORD_AUTH",
                AuthParameters={"USERNAME": self.username, "PASSWORD": self.password},
            )
            self.id_token = response["AuthenticationResult"]["IdToken"]
            print("✅ Authentication successful!")
            return True
        except self.cognito_client.exceptions.NotAuthorizedException:
            print("❌ Authentication failed: Invalid credentials")
            return False
        except self.cognito_client.exceptions.UserNotFoundException:
            print("❌ Authentication failed: User not found")
            return False
        except Exception as e:
            print(f"❌ Authentication error: {str(e)}")
            return False

    def call_endpoint(self, base_url: str, endpoint: str, region: str) -> Dict:
        full_url = f"{base_url}/{endpoint}"
        headers = {"Authorization": self.id_token, "Content-Type": "application/json"}

        start_time = time.time()
        try:
            resp = requests.get(full_url, headers=headers, timeout=30)
            latency = (time.time() - start_time) * 1000

            parsed = None
            text = resp.text
            try:
                parsed = resp.json()
            except Exception:
                parsed = None

            return {
                "region": region,
                "endpoint": endpoint,
                "status_code": resp.status_code,
                "latency_ms": round(latency, 2),
                "response": parsed if parsed is not None else text,
                "success": resp.status_code == 200,
            }
        except requests.exceptions.RequestException as e:
            latency = (time.time() - start_time) * 1000
            return {
                "region": region,
                "endpoint": endpoint,
                "status_code": 0,
                "latency_ms": round(latency, 2),
                "response": str(e),
                "success": False,
            }

    def test_endpoints_concurrent(self, endpoints: Dict[str, Dict[str, str]]) -> Dict:
        results: Dict[str, Dict] = {}

        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {}
            for region, config in endpoints.items():
                for endpoint in ["greet", "dispatch"]:
                    fut = executor.submit(self.call_endpoint, config["url"], endpoint, region)
                    futures[fut] = (region, endpoint)

            for fut in as_completed(futures):
                region, endpoint = futures[fut]
                results[f"{region}_{endpoint}"] = fut.result()

        return results

    def validate_region(self, result: Dict, expected_region: str) -> bool:
        if not result["success"]:
            return False
        resp = result["response"]
        if not isinstance(resp, dict):
            return False
        return resp.get("region", "") == expected_region

    # -----------------------------
    # ECS task verification
    # -----------------------------
    def wait_for_ecs_task(
        self,
        task_arn: str,
        cluster: str,
        expected_region: str,
        timeout_s: int = 120,
        poll_s: float = 2.0,
    ) -> Dict:
        """
        Wait until the ECS task reaches STOPPED and return a verification dict.
        """
        task_region = region_from_arn(task_arn) or expected_region
        ecs = boto3.client("ecs", region_name=task_region)

        deadline = time.time() + timeout_s
        last_desc = None

        while time.time() < deadline:
            resp = ecs.describe_tasks(cluster=cluster, tasks=[task_arn])
            tasks = resp.get("tasks", [])
            failures = resp.get("failures", [])
            if failures:
                return {
                    "success": False,
                    "region": task_region,
                    "task_arn": task_arn,
                    "cluster": cluster,
                    "error": f"describe_tasks failures: {failures}",
                }
            if not tasks:
                return {
                    "success": False,
                    "region": task_region,
                    "task_arn": task_arn,
                    "cluster": cluster,
                    "error": "describe_tasks returned no tasks",
                }

            task = tasks[0]
            last_desc = task
            status = task.get("lastStatus")

            if status == "STOPPED":
                return self._verify_stopped_task(task_region, cluster, task)

            time.sleep(poll_s)

        # Timed out
        return {
            "success": False,
            "region": task_region,
            "task_arn": task_arn,
            "cluster": cluster,
            "error": f"Timed out waiting for STOPPED after {timeout_s}s. LastStatus={last_desc.get('lastStatus') if last_desc else 'unknown'}",
            "task": last_desc,
        }

    def _verify_stopped_task(self, region: str, cluster: str, task: Dict) -> Dict:
        """
        Verify STOPPED ECS task finished successfully (exitCode == 0).
        """
        stop_code = task.get("stopCode")
        stopped_reason = task.get("stoppedReason", "")
        containers = task.get("containers", [])

        # Common infra-level failure codes: TaskFailedToStart, EssentialContainerExited, etc.
        # We mainly care about container exit code and reason.
        container_summary = []
        all_ok = True

        for c in containers:
            name = c.get("name")
            exit_code = c.get("exitCode")
            reason = c.get("reason", "")
            container_summary.append({"name": name, "exitCode": exit_code, "reason": reason})

            # Some cases have exitCode missing; treat that as failure for this assessment.
            if exit_code != 0:
                all_ok = False

        result = {
            "success": all_ok,
            "region": region,
            "cluster": cluster,
            "task_arn": task.get("taskArn"),
            "lastStatus": task.get("lastStatus"),
            "desiredStatus": task.get("desiredStatus"),
            "stopCode": stop_code,
            "stoppedReason": stopped_reason,
            "containers": container_summary,
        }

        # Extra hint about logs (helpful for debugging)
        # Not all fields exist depending on platform; don't hard-fail on it.
        try:
            log_stream_hint = None
            for c in task.get("containers", []):
                if "logStreamName" in c:
                    log_stream_hint = c["logStreamName"]
                    break
            if log_stream_hint:
                result["logStreamName"] = log_stream_hint
        except Exception:
            pass

        return result

    def verify_dispatch_tasks(self, results: Dict, timeout_s: int = 120) -> Dict:
        """
        For each successful /dispatch response, verify the ECS task completes.
        Returns a dict keyed by region with verification output.
        """
        verifications: Dict[str, Dict] = {}

        dispatch_items = [
            (k, v) for k, v in results.items()
            if v.get("endpoint") == "dispatch" and v.get("success")
        ]

        def _one_verify(region: str, dispatch_resp: Dict) -> Tuple[str, Dict]:
            resp = dispatch_resp.get("response", {})
            if not isinstance(resp, dict):
                return region, {
                    "success": False,
                    "region": region,
                    "error": f"Dispatch response not JSON dict: {resp}",
                }

            task_arn = resp.get("task_arn")
            cluster = resp.get("cluster")
            if not task_arn or not cluster:
                return region, {
                    "success": False,
                    "region": region,
                    "error": f"Missing task_arn/cluster in dispatch response: {resp}",
                }

            verification = self.wait_for_ecs_task(
                task_arn=task_arn,
                cluster=cluster,
                expected_region=region,
                timeout_s=timeout_s,
            )
            return region, verification

        # Verify tasks concurrently too
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = {}
            for _, r in dispatch_items:
                region = r["region"]
                fut = executor.submit(_one_verify, region, r)
                futures[fut] = region

            for fut in as_completed(futures):
                region, verification = fut.result()
                verifications[region] = verification

        return verifications

    # -----------------------------
    # Printing
    # -----------------------------
    def print_results(self, results: Dict, ecs_verifications: Optional[Dict] = None) -> bool:
        print("\n" + "=" * 80)
        print("📊 TEST RESULTS")
        print("=" * 80)

        for key, result in sorted(results.items()):
            region = result["region"]
            endpoint = result["endpoint"]
            status = "✅" if result["success"] else "❌"

            print(f"\n{status} Region: {region} | Endpoint: /{endpoint}")
            print(f"   Status Code: {result['status_code']}")
            print(f"   Latency: {result['latency_ms']} ms")

            if result["success"]:
                resp = result["response"]
                if isinstance(resp, dict):
                    actual_region = resp.get("region", "unknown")
                    region_match = actual_region == region
                    region_status = "✅" if region_match else "❌"
                    print(f"   {region_status} Region Validation: {actual_region} (expected: {region})")
                    print(f"   Response: {json.dumps(resp, indent=6)}")
                else:
                    print(f"   Response: {resp}")
            else:
                print(f"   Error: {result['response']}")

        # ECS task verification section
        if ecs_verifications is not None:
            print("\n" + "=" * 80)
            print("🧩 ECS TASK VERIFICATION")
            print("=" * 80)

            for region in sorted(ecs_verifications.keys()):
                v = ecs_verifications[region]
                ok = "✅" if v.get("success") else "❌"
                print(f"\n{ok} Region: {region} | ECS task completion")
                if v.get("success"):
                    print(f"   TaskArn: {v.get('task_arn')}")
                    print(f"   StopCode: {v.get('stopCode')}")
                    print(f"   StoppedReason: {v.get('stoppedReason')}")
                    print(f"   Containers: {json.dumps(v.get('containers', []), indent=6)}")
                else:
                    print(f"   Error: {v.get('error')}")
                    # Print task details if present
                    if "task" in v and v["task"]:
                        print(f"   Last task snapshot: {json.dumps(v['task'], indent=6, default=str)}")

        print("\n" + "=" * 80)
        print("📈 LATENCY COMPARISON")
        print("=" * 80)

        greet_results = {k: v for k, v in results.items() if "greet" in k and v["success"]}
        dispatch_results = {k: v for k, v in results.items() if "dispatch" in k and v["success"]}

        if greet_results:
            print("\n/greet endpoint:")
            for _, r in sorted(greet_results.items(), key=lambda x: x[1]["latency_ms"]):
                print(f"   {r['region']}: {r['latency_ms']} ms")

        if dispatch_results:
            print("\n/dispatch endpoint:")
            for _, r in sorted(dispatch_results.items(), key=lambda x: x[1]["latency_ms"]):
                print(f"   {r['region']}: {r['latency_ms']} ms")

        print("\n" + "=" * 80)

        total_tests = len(results)
        successful_tests = sum(1 for r in results.values() if r["success"])
        region_validations = sum(
            1 for r in results.values() if r["success"] and self.validate_region(r, r["region"])
        )

        ecs_ok = 0
        ecs_total = 0
        if ecs_verifications is not None:
            ecs_total = len(ecs_verifications)
            ecs_ok = sum(1 for v in ecs_verifications.values() if v.get("success"))

        print(f"✨ API Summary: {successful_tests}/{total_tests} calls passed")
        print(f"✨ Region validations: {region_validations}/{successful_tests} correct")
        if ecs_verifications is not None:
            print(f"✨ ECS task completions: {ecs_ok}/{ecs_total} successful")
        print("=" * 80 + "\n")

        api_all_ok = successful_tests == total_tests
        ecs_all_ok = True if ecs_verifications is None else (ecs_ok == ecs_total)
        return api_all_ok and ecs_all_ok


def main() -> None:
    parser = argparse.ArgumentParser(description="Test Unleash Assessment deployment")
    parser.add_argument("--user-pool-id", required=True, help="Cognito User Pool ID")
    parser.add_argument("--client-id", required=True, help="Cognito Client ID")
    parser.add_argument("--username", required=True, help="Cognito username (email)")
    parser.add_argument("--password", required=True, help="Cognito password")
    parser.add_argument("--us-east-1-url", required=True, help="API Gateway URL for us-east-1")
    parser.add_argument("--eu-west-1-url", required=True, help="API Gateway URL for eu-west-1")
    parser.add_argument("--ecs-timeout-seconds", type=int, default=120, help="Timeout waiting for ECS tasks to finish")

    args = parser.parse_args()

    tester = DeploymentTester(
        user_pool_id=args.user_pool_id,
        client_id=args.client_id,
        username=args.username,
        password=args.password,
    )

    if not tester.authenticate():
        print("\n❌ Authentication failed. Exiting...")
        sys.exit(1)

    print("\n🚀 Testing endpoints concurrently across regions...")
    endpoints = {
        "us-east-1": {"url": args.us_east_1_url},
        "eu-west-1": {"url": args.eu_west_1_url},
    }

    results = tester.test_endpoints_concurrent(endpoints)

    # Verify ECS tasks (only if /dispatch succeeded)
    ecs_verifications = tester.verify_dispatch_tasks(results, timeout_s=args.ecs_timeout_seconds)

    all_passed = tester.print_results(results, ecs_verifications=ecs_verifications)

    if all_passed:
        print("✅ All tests passed successfully!")
        sys.exit(0)

    print("❌ Some tests failed. Please review the results above.")
    sys.exit(1)


if __name__ == "__main__":
    main()
