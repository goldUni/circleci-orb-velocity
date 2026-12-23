#!/bin/bash
set -e

# Setup load testing environment

echo "Setting up load testing environment..."

# Install the specified load testing tool
# shellcheck disable=SC2194
case "<< parameters.load-test-tool >>" in
  "k6")
    echo "Installing k6..."
    if ! command -v k6 &> /dev/null; then
      sudo apt-get update
      sudo apt-get install -y gnupg lsb-release
      sudo gpg --no-default-keyring --keyring /usr/share/keyrings/k6-archive-keyring.gpg --keyserver hkp://keyserver.ubuntu.com:80 --recv-keys C5AD17C747E3415A3642D57D77C6C491D6AC1D69
      echo "deb [signed-by=/usr/share/keyrings/k6-archive-keyring.gpg] https://dl.k6.io/deb stable main | sudo tee /etc/apt/sources.list.d/k6.list"
      sudo apt-get update
      sudo apt-get install -y k6
    else
      echo "k6 is already installed"
    fi
    ;;
  "jmeter")
    echo "Installing JMeter..."
    if ! command -v jmeter &> /dev/null; then
      sudo apt-get update
      sudo apt-get install -y openjdk-11-jdk wget
      wget -q https://archive.apache.org/dist/jmeter/binaries/apache-jmeter-5.5.tgz
      tar -xzf apache-jmeter-5.5.tgz
      sudo mv apache-jmeter-5.5 /opt/jmeter
      sudo ln -s /opt/jmeter/bin/jmeter /usr/local/bin/jmeter
      rm apache-jmeter-5.5.tgz
    else
      echo "JMeter is already installed"
    fi
    ;;
  "artillery")
    echo "Installing Artillery..."
    if ! command -v artillery &> /dev/null; then
      curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
      sudo apt-get install -y nodejs
      sudo npm install -g artillery
    else
      echo "Artillery is already installed"
    fi
    ;;
  "locust")
    echo "Installing Locust..."
    if ! command -v locust &> /dev/null; then
      sudo apt-get update
      sudo apt-get install -y python3 python3-pip
      sudo pip3 install locust
    else
      echo "Locust is already installed"
    fi
    ;;
esac

# Create directories for test results
mkdir -p load-test-results
mkdir -p load-test-artifacts

# Install monitoring tools if enabled
# shellcheck disable=SC2050
if [ "<< parameters.enable-monitoring >>" = "true" ]; then
    echo "Installing monitoring tools..."
    sudo apt-get install -y jq curl htop iotop
fi

echo "Load testing environment setup complete"