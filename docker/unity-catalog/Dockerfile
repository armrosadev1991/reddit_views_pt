FROM amazoncorretto:17-alpine3.19

RUN apk add --no-cache curl bash

WORKDIR /opt/unitycatalog

RUN curl -fsSL https://github.com/unitycatalog/unitycatalog/releases/download/v0.2.0/unitycatalog-0.2.0.tar.gz \
    | tar -xz --strip-components=1

EXPOSE 8080

CMD ["bin/start-unitycatalog-server.sh"]
