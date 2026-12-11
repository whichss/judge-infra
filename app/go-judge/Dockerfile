# go-judge 공식 이미지(Debian 13)에 채점 언어 도구만 더한다. 버전은 태그로 고정한다.
FROM criyle/go-judge:v1.14.2
RUN apt-get update \
 && apt-get install -y --no-install-recommends gcc g++ libc6-dev python3 \
 && rm -rf /var/lib/apt/lists/*
