import json
import os
import urllib.error
import urllib.request


WEBHOOK_URL = os.environ.get(
    "HOMEHEED_TEST_WEBHOOK_URL",
    "https://n8n.koeff.com/webhook/relaxmascot-test-email-2",
)


def send_test(payload, name):
    print(f"Sending test: {name}...")
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        WEBHOOK_URL,
        data=data,
        headers={"User-Agent": "n8n-koeff-tooling/1.0", "Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req) as res:
            print(f"Response for {name}: {res.status} {res.read().decode()}")
    except urllib.error.HTTPError as e:
        print(f"Error for {name}: {e.code} {e.read().decode()}")


def main():
    email_html_with_table = """
<div dir="ltr">
  <div class="gmail_quote">
    ---------- Forwarded message ---------<br>
    From: <strong>Homeheed</strong> &lt;notifications@homeheed.com&gt;<br>
    Date: Tue, Apr 21, 2026 at 7:05 AM<br>
    Subject: Нови обяви за Krasimir | 20.04.2026<br>
    To: &lt;kr@koeff.com&gt;<br>
    <table>
      <tbody>
        <tr>
          <th>квартал</th><th>вид</th><th>цена</th><th>размер</th><th>€/m²</th><th>улица</th><th>линк</th>
        </tr>
        <tr>
          <td>Овча купел 1</td><td>1-стаен</td><td>€92500</td><td>40m²</td><td>2312€/m²</td><td></td>
          <td><a href="https://www.homeheed.com/see/4tiokavg42yhyc?i=example&sk=example">детайли</a></td>
        </tr>
      </tbody>
    </table>
  </div>
</div>
"""

    payload = {
        "id": "test_msg_table",
        "subject": "Fwd: Нови обяви за Krasimir | 20.04.2026",
        "from": "Krasimir Koeff <kr@koeff.com>",
        "html": email_html_with_table,
    }

    send_test(payload, "Embedded Table Email")


if __name__ == "__main__":
    main()

