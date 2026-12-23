#!/usr/bin/env python3
"""
Load Test Generator for CircleCI Orb
Generates load test scripts for various tools (k6, JMeter, Artillery, Locust)
"""
import argparse
import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
from string import Template

# Import utilities
try:
    from orb_utils import FileUtils, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import FileUtils, OrbConfig, logger


@dataclass
class LoadTestConfig:
    """Load test configuration"""

    tool: str  # k6, jmeter, artillery, locust
    target_url: str
    load_pattern: str  # constant, ramp-up, spike, stress
    max_concurrent_users: int
    test_duration: str
    ramp_up_duration: str = "2m"
    think_time: str = "1s"
    success_rate_threshold: float = 95.0
    response_time_threshold: int = 2000
    custom_headers: Dict[str, str] = None
    request_body: str = ""
    http_method: str = "GET"


class LoadTestGenerator:
    def __init__(self, config: OrbConfig):
        self.config = config

        # Load pattern configurations
        self.load_patterns = {
            "constant": {
                "description": "Constant load throughout the test",
                "stages": lambda cfg: [
                    {"duration": cfg.test_duration, "target": cfg.max_concurrent_users}
                ],
            },
            "ramp-up": {
                "description": "Gradual ramp-up to max load",
                "stages": lambda cfg: [
                    {"duration": cfg.ramp_up_duration, "target": cfg.max_concurrent_users},
                    {"duration": cfg.test_duration, "target": cfg.max_concurrent_users},
                    {"duration": "1m", "target": 0},
                ],
            },
            "spike": {
                "description": "Spike test with sudden load increase",
                "stages": lambda cfg: [
                    {"duration": "1m", "target": 100},
                    {"duration": "30s", "target": cfg.max_concurrent_users},
                    {"duration": "1m", "target": 100},
                    {"duration": "1m", "target": 0},
                ],
            },
            "stress": {
                "description": "Stress test with gradual increase beyond normal capacity",
                "stages": lambda cfg: [
                    {"duration": "2m", "target": 100},
                    {"duration": "5m", "target": 200},
                    {"duration": "2m", "target": cfg.max_concurrent_users},
                    {"duration": "5m", "target": cfg.max_concurrent_users},
                    {"duration": "2m", "target": 0},
                ],
            },
        }

    def generate_k6_script(self, config: LoadTestConfig) -> str:
        """Generate k6 JavaScript test script"""
        logger.info(f"🚀 Generating k6 script for {config.load_pattern} load pattern...")

        # Get stages for the load pattern
        stages = self.load_patterns[config.load_pattern]["stages"](config)

        # Format stages for k6
        stages_js = ",\n    ".join(
            [
                f"{{ duration: '{stage['duration']}', target: {stage['target']} }}"
                for stage in stages
            ]
        )

        # Custom headers
        headers_js = ""
        if config.custom_headers:
            headers_obj = json.dumps(config.custom_headers, indent=4)
            headers_js = f"const headers = {headers_obj};"
        else:
            headers_js = "const headers = {};"

        # Request body
        body_js = ""
        if config.request_body:
            if config.request_body.startswith("{"):
                # JSON body
                body_js = f"const payload = JSON.stringify({config.request_body});\n  headers['Content-Type'] = 'application/json';"
            else:
                body_js = f"const payload = '{config.request_body}';"
        else:
            body_js = "const payload = null;"

        # Generate k6 script using template
        k6_template = Template(
            """import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

// Custom metrics
export let errorRate = new Rate('errors');
export let responseTime = new Trend('response_time');

export let options = {
  stages: [
    $stages
  ],
  thresholds: {
    http_req_duration: ['p(95)<$response_time_threshold'], // 95% of requests under ${response_time_threshold}ms
    http_req_failed: ['rate<${success_rate_threshold_decimal}'],   // Error rate under ${success_rate_threshold_percent}%
    'errors': ['rate<0.1']  // Error rate under 10%
  },
  ext: {
    loadimpact: {
      distribution: {
        'amazon:us:ashburn': { loadZone: 'amazon:us:ashburn', percent: 100 }
      }
    }
  }
};

export default function() {
  // Configuration
  const url = '$target_url';
  $headers_js
  $body_js
  
  // Make request
  let response;
  if ('$http_method' === 'GET') {
    response = http.get(url, { headers: headers });
  } else if ('$http_method' === 'POST') {
    response = http.post(url, payload, { headers: headers });
  } else if ('$http_method' === 'PUT') {
    response = http.put(url, payload, { headers: headers });
  } else if ('$http_method' === 'DELETE') {
    response = http.del(url, payload, { headers: headers });
  }
  
  // Record custom metrics
  responseTime.add(response.timings.duration);
  errorRate.add(response.status !== 200);
  
  // Validate response
  let checkResult = check(response, {
    'status is 200': (r) => r.status === 200,
    'response time < $response_time_threshold ms': (r) => r.timings.duration < $response_time_threshold,
    'response has body': (r) => r.body.length > 0,
  });
  
  if (!checkResult) {
    console.error('Request failed:', response.status, response.body.substring(0, 100));
  }
  
  // Think time
  sleep($think_time_seconds);
}

export function handleSummary(data) {
  // Generate custom summary
  return {
    'summary.json': JSON.stringify(data, null, 2),
    'summary.html': generateHtmlReport(data),
    stdout: generateTextSummary(data)
  };
}

function generateTextSummary(data) {
  const summary = `
=== Load Test Summary ===
Target URL: $target_url
Load Pattern: $load_pattern
Max Users: $max_concurrent_users
Test Duration: $test_duration

=== Results ===
Total Requests: $${data.metrics.http_reqs.count}
Request Rate: $${data.metrics.http_reqs.rate.toFixed(2)}/s
Failed Requests: $${data.metrics.http_req_failed.rate * 100}%
Average Response Time: $${data.metrics.http_req_duration.avg.toFixed(2)}ms
95th Percentile: $${data.metrics.http_req_duration['p(95)'].toFixed(2)}ms

Generated: ${datetime.now().isoformat()}
  `;
  return summary;
}

function generateHtmlReport(data) {
  return `<!DOCTYPE html>
<html>
<head>
  <title>Load Test Report</title>
  <style>
    body { font-family: Arial, sans-serif; margin: 20px; }
    .metric { background: #f5f5f5; padding: 10px; margin: 10px 0; border-radius: 5px; }
    .pass { color: green; } .fail { color: red; }
  </style>
</head>
<body>
  <h1>Load Test Report</h1>
  <div class="metric">
    <h3>Configuration</h3>
    <p>Target: $target_url</p>
    <p>Pattern: $load_pattern</p>
    <p>Max Users: $max_concurrent_users</p>
  </div>
  <div class="metric">
    <h3>Results</h3>
    <p>Total Requests: $${data.metrics.http_reqs.count}</p>
    <p>Success Rate: $${((1 - data.metrics.http_req_failed.rate) * 100).toFixed(2)}%</p>
    <p>Average Response Time: $${data.metrics.http_req_duration.avg.toFixed(2)}ms</p>
  </div>
</body>
</html>`;
}"""
        )

        # Convert think time to seconds
        think_time_seconds = self._parse_duration_to_seconds(config.think_time)
        success_rate_threshold_decimal = (100 - config.success_rate_threshold) / 100
        success_rate_threshold_percent = 100 - config.success_rate_threshold

        # Substitute template variables
        script = k6_template.substitute(
            stages=stages_js,
            target_url=config.target_url,
            headers_js=headers_js,
            body_js=body_js,
            http_method=config.http_method,
            response_time_threshold=config.response_time_threshold,
            think_time_seconds=think_time_seconds,
            load_pattern=config.load_pattern,
            max_concurrent_users=config.max_concurrent_users,
            test_duration=config.test_duration,
            success_rate_threshold_decimal=success_rate_threshold_decimal,
            success_rate_threshold_percent=success_rate_threshold_percent,
        )

        return script

    def generate_artillery_config(self, config: LoadTestConfig) -> str:
        """Generate Artillery YAML configuration"""
        logger.info(f"🎯 Generating Artillery config for {config.load_pattern} load pattern...")

        # Convert load pattern to Artillery phases
        stages = self.load_patterns[config.load_pattern]["stages"](config)
        phases = []

        for stage in stages:
            duration_seconds = self._parse_duration_to_seconds(stage["duration"])
            if stage["target"] > 0:
                phases.append(
                    {
                        "duration": duration_seconds,
                        "arrivalRate": (
                            stage["target"] // 60 if duration_seconds >= 60 else stage["target"]
                        ),
                        "rampTo": (
                            stage["target"] // 60 if duration_seconds >= 60 else stage["target"]
                        ),
                    }
                )

        artillery_config = {
            "config": {
                "target": config.target_url,
                "phases": phases,
                "defaults": {"headers": config.custom_headers or {}},
            },
            "scenarios": [
                {
                    "name": f"{config.load_pattern} load test",
                    "flow": [
                        {
                            config.http_method.lower(): {
                                "url": "/",
                                "json": (
                                    json.loads(config.request_body)
                                    if config.request_body.startswith("{")
                                    else None
                                ),
                                "body": (
                                    config.request_body
                                    if not config.request_body.startswith("{")
                                    else None
                                ),
                            }
                        },
                        {"think": self._parse_duration_to_seconds(config.think_time)},
                    ],
                }
            ],
        }

        # Remove None values
        artillery_config["scenarios"][0]["flow"][0][config.http_method.lower()] = {
            k: v
            for k, v in artillery_config["scenarios"][0]["flow"][0][
                config.http_method.lower()
            ].items()
            if v is not None
        }

        import yaml

        return yaml.dump(artillery_config, default_flow_style=False)

    def generate_locust_script(self, config: LoadTestConfig) -> str:
        """Generate Locust Python test script"""
        logger.info(f"🐛 Generating Locust script for {config.load_pattern} load pattern...")

        # Convert headers to Python dict
        headers_py = repr(config.custom_headers) if config.custom_headers else "{}"

        # Request body handling
        data_py = ""
        if config.request_body:
            if config.request_body.startswith("{"):
                data_py = f"json={config.request_body}"
            else:
                data_py = f"data='{config.request_body}'"

        locust_template = Template(
            """from locust import HttpUser, task, between
import json

class LoadTestUser(HttpUser):
    wait_time = between($think_time_min, $think_time_max)
    
    def on_start(self):
        \"\"\"Called when a user starts\"\"\"
        self.headers = $headers_py
        print(f"Starting load test for user {{self.client.base_url}}")
    
    @task
    def load_test_request(self):
        \"\"\"Main load test request\"\"\"
        try:
            response = self.client.$http_method_lower(
                "/",
                headers=self.headers,
                $data_py
                timeout=30,
                catch_response=True
            )
            
            # Validate response
            if response.status_code == 200:
                if len(response.text) > 0:
                    response.success()
                else:
                    response.failure(f"Empty response body")
            else:
                response.failure(f"HTTP {response.status_code}")
                
            # Log response time if slow
            if response.elapsed.total_seconds() > $response_time_threshold_seconds:
                print(f"Slow response: {response.elapsed.total_seconds():.2f}s")
                
        except Exception as e:
            print(f"Request failed: {e}")

# Custom shapes for different load patterns
from locust import LoadTestShape

class $load_pattern_class(LoadTestShape):
    \"\"\"
    Load shape for $load_pattern pattern
    \"\"\"
    
    def tick(self):
        run_time = self.get_run_time()
        
        # Define stages based on load pattern
        $load_stages_python
        
        return None  # Test finished

# Usage:
# locust -f load_test.py --host=$target_url --users=$max_concurrent_users --spawn-rate=10 --run-time=$test_duration
"""
        )

        # Generate load stages Python code
        stages = self.load_patterns[config.load_pattern]["stages"](config)
        stages_python = self._generate_locust_stages(stages)

        # Convert durations
        think_time_seconds = self._parse_duration_to_seconds(config.think_time)
        think_time_min = max(1, think_time_seconds - 1)
        think_time_max = think_time_seconds + 1

        script = locust_template.substitute(
            think_time_min=think_time_min,
            think_time_max=think_time_max,
            headers_py=headers_py,
            http_method_lower=config.http_method.lower(),
            data_py=data_py,
            response_time_threshold_seconds=config.response_time_threshold / 1000,
            load_pattern_class=config.load_pattern.title().replace("-", "") + "Shape",
            load_pattern=config.load_pattern,
            load_stages_python=stages_python,
            target_url=config.target_url,
            max_concurrent_users=config.max_concurrent_users,
            test_duration=config.test_duration,
        )

        return script

    def _generate_locust_stages(self, stages: List[Dict]) -> str:
        """Generate Python code for Locust load stages"""
        conditions = []
        current_time = 0

        for stage in stages:
            duration_seconds = self._parse_duration_to_seconds(stage["duration"])
            end_time = current_time + duration_seconds

            conditions.append(
                f"""if run_time < {end_time}:
            return ({stage["target"]}, 10)  # users, spawn_rate"""
            )

            current_time = end_time

        return "\n        ".join(conditions)

    def _parse_duration_to_seconds(self, duration: str) -> int:
        """Parse duration string to seconds"""
        duration = duration.strip().lower()
        if duration.endswith("s"):
            return int(duration[:-1])
        elif duration.endswith("m"):
            return int(duration[:-1]) * 60
        elif duration.endswith("h"):
            return int(duration[:-1]) * 3600
        else:
            # Assume seconds if no unit
            try:
                return int(duration)
            except ValueError:
                return 60  # Default to 1 minute

    def generate_load_test(
        self,
        tool: str,
        target_url: str,
        load_pattern: str = "constant",
        max_concurrent_users: int = 100,
        test_duration: str = "5m",
        **kwargs,
    ) -> str:
        """Generate load test script for specified tool"""

        # Validate tool
        supported_tools = ["k6", "artillery", "locust", "jmeter"]
        if tool not in supported_tools:
            raise ValueError(f"Unsupported tool: {tool}. Supported: {supported_tools}")

        # Validate load pattern
        if load_pattern not in self.load_patterns:
            raise ValueError(
                f"Unsupported load pattern: {load_pattern}. Supported: {list(self.load_patterns.keys())}"
            )

        # Create configuration
        config = LoadTestConfig(
            tool=tool,
            target_url=target_url,
            load_pattern=load_pattern,
            max_concurrent_users=max_concurrent_users,
            test_duration=test_duration,
            ramp_up_duration=kwargs.get("ramp_up_duration", "2m"),
            think_time=kwargs.get("think_time", "1s"),
            success_rate_threshold=kwargs.get("success_rate_threshold", 95.0),
            response_time_threshold=kwargs.get("response_time_threshold", 2000),
            custom_headers=kwargs.get("custom_headers"),
            request_body=kwargs.get("request_body", ""),
            http_method=kwargs.get("http_method", "GET"),
        )

        logger.info(f"🔧 Generating {tool} load test script...")
        logger.info(f"Target: {target_url}")
        logger.info(f"Pattern: {load_pattern}")
        logger.info(f"Max Users: {max_concurrent_users}")
        logger.info(f"Duration: {test_duration}")

        # Generate script based on tool
        if tool == "k6":
            script = self.generate_k6_script(config)
            filename = "load-test.js"
        elif tool == "artillery":
            script = self.generate_artillery_config(config)
            filename = "load-test.yml"
        elif tool == "locust":
            script = self.generate_locust_script(config)
            filename = "locustfile.py"
        elif tool == "jmeter":
            # JMeter would require XML generation - placeholder for now
            script = f"# JMeter test plan for {target_url}\n# TODO: Implement JMeter XML generation"
            filename = "load-test.jmx"

        # Write script to file
        output_path = Path(filename)
        with open(output_path, "w") as f:
            f.write(script)

        logger.info(f"✅ Generated {tool} script: {filename}")

        return str(output_path)


def main():
    """Main load test generator logic"""
    parser = argparse.ArgumentParser(description="Generate load test scripts for various tools")
    parser.add_argument(
        "--tool",
        required=True,
        choices=["k6", "artillery", "locust", "jmeter"],
        help="Load testing tool",
    )
    parser.add_argument("--target-url", required=True, help="Target URL for load testing")
    parser.add_argument(
        "--load-pattern",
        default="constant",
        choices=["constant", "ramp-up", "spike", "stress"],
        help="Load pattern",
    )
    parser.add_argument(
        "--max-concurrent-users", type=int, default=100, help="Maximum concurrent users"
    )
    parser.add_argument("--test-duration", default="5m", help="Test duration (e.g., 5m, 30s)")
    parser.add_argument("--ramp-up-duration", default="2m", help="Ramp-up duration")
    parser.add_argument("--think-time", default="1s", help="Think time between requests")
    parser.add_argument(
        "--success-rate-threshold",
        type=float,
        default=95.0,
        help="Success rate threshold percentage",
    )
    parser.add_argument(
        "--response-time-threshold", type=int, default=2000, help="Response time threshold in ms"
    )
    parser.add_argument(
        "--http-method", default="GET", choices=["GET", "POST", "PUT", "DELETE"], help="HTTP method"
    )
    parser.add_argument("--request-body", default="", help="Request body (JSON or text)")
    parser.add_argument("--custom-headers", help="Custom headers as JSON string")

    args = parser.parse_args()

    try:
        config = OrbConfig()
        generator = LoadTestGenerator(config)

        # Parse custom headers if provided
        custom_headers = None
        if args.custom_headers:
            try:
                custom_headers = json.loads(args.custom_headers)
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON for custom headers: {e}")
                return 1

        # Generate load test script
        script_path = generator.generate_load_test(
            tool=args.tool,
            target_url=args.target_url,
            load_pattern=args.load_pattern,
            max_concurrent_users=args.max_concurrent_users,
            test_duration=args.test_duration,
            ramp_up_duration=args.ramp_up_duration,
            think_time=args.think_time,
            success_rate_threshold=args.success_rate_threshold,
            response_time_threshold=args.response_time_threshold,
            http_method=args.http_method,
            request_body=args.request_body,
            custom_headers=custom_headers,
        )

        print(f"Generated load test script: {script_path}")
        return 0

    except Exception as e:
        logger.error(f"Load test generator failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
