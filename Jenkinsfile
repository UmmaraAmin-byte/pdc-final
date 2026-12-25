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
    }

    post {
        success { echo 'Pipeline completed successfully.' }
        failure { echo 'Pipeline failed. Later stages were not executed.' }
    }
}
