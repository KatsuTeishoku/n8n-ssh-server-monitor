FROM alpine:3.20

RUN apk add --no-cache openssh-server procps coreutils bash jq     && adduser -D -s /bin/bash -u 1000 n8nmon     && sed -i 's/^n8nmon:!/n8nmon:*/' /etc/shadow     && mkdir -p /var/run/sshd /var/lib/sshmon-faults /run/ssh-pubkey /home/n8nmon/.ssh     && chown -R n8nmon:n8nmon /home/n8nmon/.ssh     && chmod 700 /home/n8nmon/.ssh

COPY sshd_config /etc/ssh/sshd_config
COPY sshmon-probe /usr/local/bin/sshmon-probe
COPY sshmon-diag /usr/local/bin/sshmon-diag
COPY entrypoint.sh /usr/local/bin/entrypoint.sh

RUN chmod 0755 /usr/local/bin/sshmon-probe /usr/local/bin/sshmon-diag /usr/local/bin/entrypoint.sh     && chmod 0644 /etc/ssh/sshd_config

EXPOSE 22
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
