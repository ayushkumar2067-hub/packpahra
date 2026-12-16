FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go test ./... && CGO_ENABLED=0 go build -o /gateway .
FROM alpine:3.22
COPY --from=build /gateway /gateway
USER 65534
ENTRYPOINT ["/gateway"]
