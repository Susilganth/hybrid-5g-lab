// Idempotent Open5GS subscriber provisioner (3GPP lab test vector only)
const imsi = process.env.UE_IMSI || "999700000000001";
const key = process.env.UE_KEY || "465B5CE8B199B49FAA5F0A2EE238A6BC";
const opc = process.env.UE_OPC || "E8ED289DEBA952E4283B54E88E6183CA";
const dnn = process.env.DNN || "internet";
const sst = parseInt(process.env.SST || "1", 10);
const sd = process.env.SD || "000001";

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
    sqn: NumberLong(0)
  },
  ambr: {
    downlink: { value: NumberLong(1), unit: NumberInt(3) },
    uplink: { value: NumberLong(1), unit: NumberInt(3) }
  },
  slice: [
    {
      sst: NumberInt(sst),
      sd: sd,
      default_indicator: true,
      session: [
        {
          name: dnn,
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
            downlink: { value: NumberLong(1), unit: NumberInt(3) },
            uplink: { value: NumberLong(1), unit: NumberInt(3) }
          },
          pcc_rule: []
        }
      ]
    }
  ],
  __v: NumberInt(0)
});

print("PROVISIONED_SUBSCRIBER: " + imsi + " (DNN=" + dnn + ", SST=" + sst + ", SD=" + sd + ")");
