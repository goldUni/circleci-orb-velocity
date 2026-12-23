#!/usr/bin/env python3
"""
Framework Detector for CircleCI Orb
Advanced project framework and technology stack detection
"""
import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Import utilities
try:
    from orb_utils import FileUtils, OrbConfig, logger
except ImportError:
    # For local development
    sys.path.insert(0, os.path.dirname(__file__))
    from orb_utils import FileUtils, OrbConfig, logger


@dataclass
class FrameworkInfo:
    """Framework information"""

    name: str
    confidence: str  # high, medium, low
    version: Optional[str] = None
    sub_frameworks: List[str] = field(default_factory=list)
    build_tools: List[str] = field(default_factory=list)
    package_managers: List[str] = field(default_factory=list)


@dataclass
class DetectionResult:
    """Framework detection result"""

    primary_framework: str
    detected_frameworks: List[FrameworkInfo]
    build_tool: str
    package_manager: str
    runtime: str
    project_structure: Dict[str, bool]
    dependency_analysis: Dict[str, List[str]]
    recommendations: List[str] = field(default_factory=list)


class FrameworkDetector:
    def __init__(self, config: OrbConfig):
        self.config = config

        # Framework detection patterns
        self.detection_patterns = {
            "nodejs": {
                "files": ["package.json"],
                "confidence": "high",
                "sub_frameworks": ["react", "vue", "angular", "nextjs", "express", "nestjs"],
                "package_managers": ["pnpm", "yarn", "npm"],
                "build_tools": ["webpack", "vite", "rollup"],
            },
            "python": {
                "files": ["requirements.txt", "setup.py", "pyproject.toml", "Pipfile"],
                "confidence": "high",
                "sub_frameworks": ["django", "flask", "fastapi"],
                "package_managers": ["poetry", "pipenv", "pip"],
                "build_tools": ["setuptools", "poetry"],
            },
            "java": {
                "files": ["pom.xml", "build.gradle", "build.gradle.kts"],
                "confidence": "high",
                "sub_frameworks": ["spring", "quarkus", "micronaut"],
                "package_managers": ["maven", "gradle"],
                "build_tools": ["maven", "gradle"],
            },
            "go": {
                "files": ["go.mod", "go.sum"],
                "confidence": "high",
                "sub_frameworks": ["gin", "echo", "fiber"],
                "package_managers": ["go"],
                "build_tools": ["go"],
            },
            "rust": {
                "files": ["Cargo.toml", "Cargo.lock"],
                "confidence": "high",
                "sub_frameworks": ["actix", "rocket", "warp"],
                "package_managers": ["cargo"],
                "build_tools": ["cargo"],
            },
            "php": {
                "files": ["composer.json", "composer.lock"],
                "confidence": "high",
                "sub_frameworks": ["laravel", "symfony"],
                "package_managers": ["composer"],
                "build_tools": ["composer"],
            },
            "ruby": {
                "files": ["Gemfile", "Gemfile.lock"],
                "confidence": "high",
                "sub_frameworks": ["rails", "sinatra"],
                "package_managers": ["bundler"],
                "build_tools": ["bundler"],
            },
            "dotnet": {
                "files": ["*.csproj", "*.sln", "*.fsproj"],
                "confidence": "high",
                "sub_frameworks": ["aspnet", "blazor"],
                "package_managers": ["nuget"],
                "build_tools": ["dotnet", "msbuild"],
            },
            "docker": {
                "files": ["Dockerfile", "docker-compose.yml"],
                "confidence": "medium",
                "sub_frameworks": [],
                "package_managers": ["docker"],
                "build_tools": ["docker"],
            },
        }

    def detect_frameworks(
        self,
        project_path: str = ".",
        scan_depth: int = 3,
        include_dependencies: bool = True,
        cache_results: bool = False,
    ) -> DetectionResult:
        """Detect frameworks in the project"""

        project_path = Path(project_path)
        logger.info(f"🔍 Detecting frameworks in {project_path.absolute()}...")

        detected_frameworks = []
        dependency_analysis = {}

        # Detect frameworks based on file patterns
        for framework_name, framework_config in self.detection_patterns.items():
            framework_info = self._detect_framework(
                framework_name, framework_config, project_path, include_dependencies
            )
            if framework_info:
                detected_frameworks.append(framework_info)

                # Analyze dependencies for this framework
                if include_dependencies:
                    deps = self._analyze_dependencies(framework_name, project_path)
                    if deps:
                        dependency_analysis[framework_name] = deps

        # Analyze project structure
        project_structure = self._analyze_project_structure(project_path)

        # Determine primary framework
        primary_framework = self._determine_primary_framework(detected_frameworks)

        # Determine build tool and package manager
        build_tool, package_manager = self._determine_build_tools(
            detected_frameworks, primary_framework
        )

        # Determine runtime
        runtime = self._determine_runtime(primary_framework)

        # Generate recommendations
        recommendations = self._generate_recommendations(detected_frameworks, project_structure)

        result = DetectionResult(
            primary_framework=primary_framework,
            detected_frameworks=detected_frameworks,
            build_tool=build_tool,
            package_manager=package_manager,
            runtime=runtime,
            project_structure=project_structure,
            dependency_analysis=dependency_analysis,
            recommendations=recommendations,
        )

        # Cache results if requested
        if cache_results:
            self._cache_results(result, project_path)

        logger.info(f"✅ Framework detection completed")
        logger.info(f"🎯 Primary framework: {primary_framework}")
        logger.info(f"🔧 Build tool: {build_tool}")
        logger.info(f"📦 Package manager: {package_manager}")

        return result

    def _detect_framework(
        self,
        framework_name: str,
        framework_config: Dict,
        project_path: Path,
        include_dependencies: bool,
    ) -> Optional[FrameworkInfo]:
        """Detect a specific framework"""

        detection_files = framework_config["files"]
        found_files = []

        # Check for detection files
        for file_pattern in detection_files:
            if "*" in file_pattern:
                matches = list(project_path.glob(file_pattern))
                if matches:
                    found_files.extend([m.name for m in matches])
            else:
                file_path = project_path / file_pattern
                if file_path.exists():
                    found_files.append(file_pattern)

        if not found_files:
            return None

        logger.info(f"🎯 Detected {framework_name} (files: {found_files})")

        # Detect sub-frameworks
        sub_frameworks = []
        if include_dependencies:
            sub_frameworks = self._detect_sub_frameworks(framework_name, project_path)

        return FrameworkInfo(
            name=framework_name,
            confidence=framework_config["confidence"],
            sub_frameworks=sub_frameworks,
            build_tools=framework_config["build_tools"],
            package_managers=framework_config["package_managers"],
        )

    def _detect_sub_frameworks(self, framework_name: str, project_path: Path) -> List[str]:
        """Detect sub-frameworks within a framework"""
        sub_frameworks = []

        # For Node.js, check package.json dependencies
        if framework_name == "nodejs":
            package_json_path = project_path / "package.json"
            if package_json_path.exists():
                try:
                    data = FileUtils.read_json(str(package_json_path))
                    all_deps = {}
                    all_deps.update(data.get("dependencies", {}))
                    all_deps.update(data.get("devDependencies", {}))

                    # Check for common frameworks
                    if "react" in all_deps or "@types/react" in all_deps:
                        sub_frameworks.append("react")
                    if "vue" in all_deps:
                        sub_frameworks.append("vue")
                    if "@angular/core" in all_deps:
                        sub_frameworks.append("angular")
                    if "next" in all_deps:
                        sub_frameworks.append("nextjs")
                    if "express" in all_deps:
                        sub_frameworks.append("express")
                    if "@nestjs/core" in all_deps:
                        sub_frameworks.append("nestjs")
                except:
                    pass

        # For Python, check requirements files
        elif framework_name == "python":
            req_file = project_path / "requirements.txt"
            if req_file.exists():
                try:
                    content = FileUtils.read_file(str(req_file))
                    if "Django" in content or "django" in content:
                        sub_frameworks.append("django")
                    if "Flask" in content or "flask" in content:
                        sub_frameworks.append("flask")
                    if "fastapi" in content or "FastAPI" in content:
                        sub_frameworks.append("fastapi")
                except:
                    pass

        return sub_frameworks

    def _analyze_dependencies(self, framework_name: str, project_path: Path) -> List[str]:
        """Analyze dependencies for a framework"""
        dependencies = []

        if framework_name == "nodejs":
            package_json = project_path / "package.json"
            if package_json.exists():
                try:
                    data = FileUtils.read_json(str(package_json))
                    deps = data.get("dependencies", {})
                    dev_deps = data.get("devDependencies", {})
                    dependencies.extend(list(deps.keys())[:10])  # First 10
                    dependencies.extend(list(dev_deps.keys())[:10])  # First 10
                except:
                    pass

        elif framework_name == "python":
            req_file = project_path / "requirements.txt"
            if req_file.exists():
                try:
                    content = FileUtils.read_file(str(req_file))
                    for line in content.split("\n")[:20]:  # First 20 lines
                        line = line.strip()
                        if line and not line.startswith("#"):
                            pkg_name = re.split(r"[>=<!=]", line)[0].strip()
                            if pkg_name:
                                dependencies.append(pkg_name)
                except:
                    pass

        return dependencies

    def _analyze_project_structure(self, project_path: Path) -> Dict[str, bool]:
        """Analyze project structure"""
        structure = {
            "has_tests": False,
            "has_docs": False,
            "has_config": False,
            "has_ci_cd": False,
            "has_docker": False,
        }

        # Check for common directories and files
        test_indicators = ["test", "tests", "__tests__", "spec", "specs"]
        doc_indicators = ["docs", "doc", "documentation"]
        config_indicators = ["config", "configs", ".config"]
        ci_indicators = [".github", ".gitlab-ci.yml", ".circleci", "Jenkinsfile"]
        docker_indicators = ["Dockerfile", "docker-compose.yml"]

        for item in project_path.iterdir():
            item_name = item.name.lower()

            if any(test in item_name for test in test_indicators):
                structure["has_tests"] = True

            if any(doc in item_name for doc in doc_indicators):
                structure["has_docs"] = True

            if any(config in item_name for config in config_indicators):
                structure["has_config"] = True

            if any(ci in item_name for ci in ci_indicators):
                structure["has_ci_cd"] = True

            if any(docker in item_name for docker in docker_indicators):
                structure["has_docker"] = True

        return structure

    def _determine_primary_framework(self, frameworks: List[FrameworkInfo]) -> str:
        """Determine the primary framework"""
        if not frameworks:
            return "unknown"

        # Sort by confidence and number of sub-frameworks
        def framework_score(fw: FrameworkInfo) -> int:
            confidence_scores = {"high": 3, "medium": 2, "low": 1}
            base_score = confidence_scores.get(fw.confidence, 0)
            sub_framework_score = len(fw.sub_frameworks)
            return base_score + sub_framework_score

        frameworks.sort(key=framework_score, reverse=True)
        return frameworks[0].name

    def _determine_build_tools(
        self, frameworks: List[FrameworkInfo], primary_framework: str
    ) -> Tuple[str, str]:
        """Determine build tool and package manager"""
        build_tool = ""
        package_manager = ""

        # Find primary framework info
        for fw in frameworks:
            if fw.name == primary_framework:
                if fw.build_tools:
                    build_tool = fw.build_tools[0]
                if fw.package_managers:
                    package_manager = fw.package_managers[0]
                break

        return build_tool, package_manager

    def _determine_runtime(self, primary_framework: str) -> str:
        """Determine runtime environment"""
        runtime_mapping = {
            "nodejs": "node",
            "python": "python",
            "java": "jvm",
            "go": "go",
            "rust": "rust",
            "php": "php",
            "ruby": "ruby",
            "dotnet": "dotnet",
        }

        return runtime_mapping.get(primary_framework, primary_framework)

    def _generate_recommendations(
        self, frameworks: List[FrameworkInfo], structure: Dict[str, bool]
    ) -> List[str]:
        """Generate recommendations based on detection results"""
        recommendations = []

        if not structure["has_tests"]:
            recommendations.append("Consider adding automated tests")

        if not structure["has_docs"]:
            recommendations.append("Consider adding project documentation")

        if not structure["has_ci_cd"]:
            recommendations.append("Consider setting up CI/CD pipeline")

        return recommendations

    def _cache_results(self, result: DetectionResult, project_path: Path):
        """Cache detection results"""
        cache_dir = project_path / ".velocity-cache"
        cache_dir.mkdir(exist_ok=True)

        cache_data = {
            "timestamp": datetime.now().isoformat(),
            "primary_framework": result.primary_framework,
            "build_tool": result.build_tool,
            "package_manager": result.package_manager,
            "runtime": result.runtime,
        }

        FileUtils.write_json(str(cache_dir / "framework-detection.json"), cache_data)

    def generate_detection_report(
        self,
        result: DetectionResult,
        output_format: str = "json",
        output_dir: str = "framework-detection-results",
    ):
        """Generate detection report"""

        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True)

        if output_format == "json":
            report_data = {
                "timestamp": datetime.now().isoformat(),
                "primary_framework": result.primary_framework,
                "detected_frameworks": [fw.name for fw in result.detected_frameworks],
                "build_tool": result.build_tool,
                "package_manager": result.package_manager,
                "runtime": result.runtime,
                "project_structure": result.project_structure,
                "recommendations": result.recommendations,
            }

            FileUtils.write_json(str(output_path / "detection.json"), report_data)

        elif output_format == "yaml":
            yaml_content = f"""timestamp: {datetime.now().isoformat()}
primary_framework: {result.primary_framework}
detected_frameworks:
{chr(10).join(f"  - {fw.name}" for fw in result.detected_frameworks)}
build_tool: {result.build_tool}
package_manager: {result.package_manager}
runtime: {result.runtime}
"""

            with open(output_path / "detection.yaml", "w") as f:
                f.write(yaml_content)

        else:  # text format
            text_content = f"""Framework Detection Results
==========================

Primary Framework: {result.primary_framework}
Build Tool: {result.build_tool}
Package Manager: {result.package_manager}
Runtime: {result.runtime}

Detected Frameworks:
{chr(10).join(f"- {fw.name}" for fw in result.detected_frameworks)}

Recommendations:
{chr(10).join(f"- {rec}" for rec in result.recommendations)}

Generated: {datetime.now().isoformat()}
"""

            with open(output_path / "detection.txt", "w") as f:
                f.write(text_content)


def main():
    """Main framework detection logic"""
    parser = argparse.ArgumentParser(description="Detect project framework and technology stack")
    parser.add_argument("--project-path", default=".", help="Path to project directory")
    parser.add_argument("--scan-depth", type=int, default=3, help="Directory scan depth")
    parser.add_argument(
        "--include-dependencies",
        action="store_true",
        default=True,
        help="Include dependency analysis",
    )
    parser.add_argument("--cache-results", action="store_true", help="Cache detection results")
    parser.add_argument(
        "--output-format", choices=["json", "yaml", "text"], default="json", help="Output format"
    )
    parser.add_argument(
        "--output-dir", default="framework-detection-results", help="Output directory"
    )

    args = parser.parse_args()

    try:
        config = OrbConfig()
        detector = FrameworkDetector(config)

        # Detect frameworks
        result = detector.detect_frameworks(
            project_path=args.project_path,
            scan_depth=args.scan_depth,
            include_dependencies=args.include_dependencies,
            cache_results=args.cache_results,
        )

        # Generate report
        detector.generate_detection_report(result, args.output_format, args.output_dir)

        # Output summary
        print(f"Primary Framework: {result.primary_framework}")
        print(f"Build Tool: {result.build_tool}")
        print(f"Package Manager: {result.package_manager}")
        print(f"Runtime: {result.runtime}")

        return 0

    except Exception as e:
        logger.error(f"Framework detection failed: {e}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
