pipeline {
    agent any

    options {
        skipDefaultCheckout()
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 60, unit: 'MINUTES')
    }

    // Start automatically when GitHub sends a push webhook
    triggers {
        githubPush()
    }

    parameters {
        booleanParam(name: 'RUN_CLEANUP', defaultValue: false, description: 'Remove the shop, monitoring, containers and local images at the end')
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '10', description: 'Minutes to wait before cleanup, so the application and dashboards can be checked')
    }

    environment {
        SERVICES = 'user-service product-service order-service frontend'
        DOCKERHUB_USER = 'ummara11'
        IMAGE_TAG = "${BUILD_NUMBER}"
    }

    stages {
        stage('Code Fetch') {
            steps {
                deleteDir()
                script {
                    def scmInfo = checkout(scm)
                    echo "Repository : ${scmInfo.GIT_URL}"
                    echo "Branch     : ${scmInfo.GIT_BRANCH}"
                    echo "Commit     : ${scmInfo.GIT_COMMIT}"
                    echo 'Checkout   : SUCCESS'
                }
                sh 'git log -1 --stat && ls -la'
            }
        }

        // Docker is the build agent: dependencies are installed in a Python container.
        // If any command fails, Jenkins skips every later stage.
        stage('Code Build') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                sh '''
                    set -e
                    for service in $SERVICES; do
                        echo "===== Building $service ====="
                        python -m venv ".venvs/$service"
                        ".venvs/$service/bin/python" -m pip install --quiet -r "$service/requirements-dev.txt"
                        ".venvs/$service/bin/python" -m pip check
                        ".venvs/$service/bin/python" -m compileall -q "$service"
                        echo "$service: BUILD SUCCESS"
                    done
                '''
            }
        }

        stage('Unit Testing') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    args '-e HOME=/tmp'
                    reuseNode true
                }
            }
            steps {
                // Test every service, then fail the stage if any of them failed
                sh '''
                    set +e
                    failed=0
                    mkdir -p reports/unit
                    for service in $SERVICES; do
                        echo "===== Testing $service ====="
                        (cd "$service" && "../.venvs/$service/bin/python" -m pytest -v \
                            -o junit_suite_name="$service" \
                            --junitxml="../reports/unit/$service.xml") || failed=1
                    done
                    exit $failed
                '''
            }
            post {
                always {
                    junit 'reports/unit/*.xml'
                }
            }
        }

        // Each image gets the build number as its tag, plus "latest".
        // Nothing is pushed unless all four images build successfully.
        stage('Docker Image Creation') {
            steps {
                script {
                    def images = []
                    for (service in env.SERVICES.split(' ')) {
                        echo "===== Building image for ${service} ====="
                        images << docker.build("${env.DOCKERHUB_USER}/pdc-shop-${service}:${env.IMAGE_TAG}", "./${service}")
                    }
                    docker.withRegistry('https://index.docker.io/v1/', 'dockerhub') {
                        for (image in images) {
                            image.push()
                            image.push('latest')
                        }
                    }
                }
                sh 'docker images | grep "$DOCKERHUB_USER/pdc-shop"'
            }
        }

        // Runs the new images with a real database and tests them in Chrome.
        stage('Functional Testing') {
            environment {
                COMPOSE_PROJECT_NAME = 'pdc-functional'
                COMPOSE_FILE = 'docker-compose.yml:docker-compose.test.yml'
                FRONTEND_PORT = '0'
                APP_URL = 'http://frontend:5000'
                SELENIUM_URL = 'http://selenium:4444'
                READY_URLS = 'http://user-service:5001/ready http://product-service:5002/ready http://order-service:5003/ready http://frontend:5000/health http://selenium:4444/status'
                REPORT_DIR = '../reports/functional'
            }
            steps {
                sh '''
                    set -e
                    mkdir -p reports/functional
                    docker compose down -v --remove-orphans
                    docker compose up -d --no-build
                '''
                script {
                    docker.image('python:3.12-slim').inside('--network pdc-functional_default -e HOME=/tmp') {
                        sh '''
                            set -e
                            python -m venv .venvs/functional
                            .venvs/functional/bin/python -m pip install --quiet -r functional-tests/requirements.txt
                            cd functional-tests
                            ../.venvs/functional/bin/python -m pytest -v -p no:cacheprovider \
                                -o junit_suite_name=functional \
                                --junitxml=../reports/functional/results.xml
                        '''
                    }
                }
            }
            post {
                always {
                    sh 'docker compose logs --no-color > reports/functional/containers.log 2>&1 || true'
                    junit allowEmptyResults: true, testResults: 'reports/functional/results.xml'
                    archiveArtifacts allowEmptyArchive: true, artifacts: 'reports/functional/**'
                    publishHTML(target: [
                        allowMissing: true,
                        alwaysLinkToLastBuild: true,
                        keepAll: true,
                        reportDir: 'reports/functional',
                        reportFiles: 'index.html',
                        reportName: 'Functional Test Report'
                    ])
                }
                cleanup {
                    sh 'docker compose down -v --remove-orphans || true'
                }
            }
        }

        // Applies the YAML files with this build's images. After the first
        // deployment, every run is a rolling update with no downtime.
        stage('Kubernetes Deployment') {
            steps {
                sh '''
                    set -e
                    kubectl get nodes
                    mkdir -p rendered
                    for file in k8s/*.yaml; do
                        sed "s/IMAGE_TAG/$IMAGE_TAG/g" "$file" > "rendered/$(basename "$file")"
                    done
                    kubectl apply -f rendered/
                    kubectl -n pdc-shop rollout status deployment/database --timeout=300s
                    for service in $SERVICES; do
                        kubectl -n pdc-shop rollout status "deployment/$service" --timeout=300s
                    done
                '''
                sh '''
                    set -e
                    echo "===== Deployed resources ====="
                    kubectl -n pdc-shop get deployments,pods,services,hpa,pvc -o wide
                    kubectl get pv pdc-shop-db-pv
                    echo "===== Application check ====="
                    node_ip=$(kubectl get nodes -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')
                    curl --fail --silent --show-error --retry 10 --retry-delay 3 --retry-all-errors "http://$node_ip:30080/health"
                    for target in user-service:5001 product-service:5002 order-service:5003; do
                        kubectl -n pdc-shop exec deployment/frontend -- python -c \
                            "import requests; r = requests.get('http://$target/ready', timeout=10); r.raise_for_status(); print('$target', r.json())"
                    done
                '''
            }
            post {
                failure {
                    sh 'kubectl -n pdc-shop get pods -o wide || true'
                    sh 'kubectl -n pdc-shop get events --sort-by=.lastTimestamp | tail -40 || true'
                }
            }
        }

        // Uses the existing Prometheus and Grafana, or installs them if they are missing.
        stage('Monitoring Setup') {
            steps {
                sh '''
                    set -e
                    if ! helm list -n monitoring --deployed -q | grep -qx prometheus; then
                        helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
                        helm repo update prometheus-community
                        helm upgrade --install prometheus prometheus-community/kube-prometheus-stack \
                            --version 96.9.1 -n monitoring --create-namespace \
                            -f monitoring/values.yaml --wait --timeout 10m
                    fi
                    kubectl apply -f monitoring/service-monitor.yaml -f monitoring/access.yaml
                    kubectl -n monitoring create configmap pdc-shop-dashboard \
                        --from-file=pdc-shop.json=monitoring/dashboard.json --dry-run=client -o yaml \
                        | kubectl label --local -f - grafana_dashboard=1 -o yaml \
                        | kubectl apply -f -
                    kubectl -n monitoring rollout status deployment/prometheus-grafana --timeout=300s
                    python3 monitoring/check_targets.py
                '''
            }
        }

        // Runs only when RUN_CLEANUP is ticked, so normal builds keep the shop online.
        stage('Cleanup') {
            when {
                expression { params.RUN_CLEANUP }
            }
            steps {
                echo "Cleanup starts in ${params.CLEANUP_DELAY_MINUTES} minutes. Check the application and Grafana now."
                sleep(time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES')
                sh '''
                    set -e
                    echo "===== Removing the application from Kubernetes ====="
                    kubectl delete -f rendered/ --ignore-not-found --timeout=300s
                    docker exec minikube rm -rf /data/pdc-shop-db

                    echo "===== Removing Prometheus and Grafana ====="
                    kubectl delete -f monitoring/service-monitor.yaml -f monitoring/access.yaml --ignore-not-found || true
                    # The operator must release these two before it is removed, or the uninstall hangs
                    managed="prometheuses.monitoring.coreos.com,alertmanagers.monitoring.coreos.com"
                    kubectl -n monitoring delete "$managed" --all --timeout=120s || true
                    for item in $(kubectl -n monitoring get "$managed" -o name 2>/dev/null); do
                        kubectl -n monitoring patch "$item" --type merge -p '{"metadata":{"finalizers":null}}' || true
                    done
                    if helm status prometheus -n monitoring >/dev/null 2>&1; then
                        helm uninstall prometheus -n monitoring --wait --timeout 5m
                    fi
                    kubectl delete namespace monitoring --ignore-not-found --timeout=300s
                '''
                sh '''
                    echo "===== Removing application containers and images ====="
                    docker ps -aq --filter label=com.docker.compose.project=pdc-functional | xargs -r docker rm -f
                    docker ps -aq --filter name=shop-load | xargs -r docker rm -f
                    docker images -q --filter "reference=$DOCKERHUB_USER/pdc-shop-*" | sort -u | xargs -r docker rmi -f
                    docker exec minikube crictl images | awk '/pdc-shop-/ {print $3}' | sort -u \
                        | xargs -r -n1 docker exec minikube crictl --timeout=120s rmi || true

                    echo "===== What is left (should be empty) ====="
                    kubectl get namespace pdc-shop monitoring --ignore-not-found
                    kubectl get pv pdc-shop-db-pv --ignore-not-found
                    docker ps -a --filter label=com.docker.compose.project=pdc-functional --format '{{.Names}}'
                    docker images --filter "reference=$DOCKERHUB_USER/pdc-shop-*" --format '{{.Repository}}:{{.Tag}}'
                    echo "Cleanup finished"
                '''
            }
        }
    }

    post {
        success { echo 'Pipeline completed successfully.' }
        failure { echo 'Pipeline failed. Later stages were not executed.' }
    }
}
