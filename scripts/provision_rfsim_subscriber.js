// Provision a second subscriber for OAI RFsimulator NR-UE (avoids SQN collision with UERANSIM UE)
const imsi = "999700000000002";
const key = "465B5CE8B199B49FAA5F0A2EE238A6BC";
const opc = "E8ED289DEBA952E4283B54E88E6183CA";

db.subscribers.deleteOne({ imsi });
db.subscribers.insertOne({
  imsi,
  schema_version: NumberInt(1),
  msisdn: [],
  imeisv: [],
  mme_host: [],
  mme_realm: [],
  purge_flag: [],
  access_restriction_data: NumberInt(32),
  subscriber_status: NumberInt(0),
  operator_determined_barring: NumberInt(0),
  network_access_mode: NumberInt(0),
  subscribed_rau_tau_timer: NumberInt(12),
  security: {
    k: key,
    op: null,
    opc: opc,
    amf: "8000",
    sqn: NumberLong("0")
  },
  ambr: {
    downlink: { value: NumberInt(1), unit: NumberInt(3) },
    uplink: { value: NumberInt(1), unit: NumberInt(3) }
  },
  slice: [
    {
      sst: NumberInt(1),
      sd: "000001",
      default_indicator: true,
      session: [
        {
          name: "internet",
          type: NumberInt(3),
          qos: {
            index: NumberInt(9),
            arp: {
              priority_level: NumberInt(8),
              pre_emption_capability: NumberInt(1),
              pre_emption_vulnerability: NumberInt(1)
            }
          },
          ambr: {
            downlink: { value: NumberInt(1), unit: NumberInt(3) },
            uplink: { value: NumberInt(1), unit: NumberInt(3) }
          },
          pcc_rule: []
        }
      ]
    }
  ],
  __v: NumberInt(0)
});

print("PROVISIONED_RFSIM_SUBSCRIBER: " + imsi);
