export type Sample = {
  id: string;
  title: string;
  text: string;
  note: string;
};

export const sampleMessages: Sample[] = [
  {
    id: "wa",
    title: "WhatsApp scan",
    note: "It claims to be official",
    text: "【WhatsApp安全中心】您的账号将于今晚停用。请立即扫码验证，否则无法登录。此为官方通知，请勿告诉他人。",
  },
  {
    id: "dad",
    title: "New number, send money",
    note: "A parent or a child might just do it",
    text: "爸，我手机摔坏了，这是新号码。先别打给妈妈。公司要我交保证金，你扫这个码把钱转给我，很急。",
  },
  {
    id: "bank",
    title: "Bank freeze",
    note: "The link looks like a notice",
    text: "工商银行通知：您的户口出现异常登录，资金已被临时冻结。请点击链接并填写验证码解除：http://secure-bank-check.example/u",
  },
  {
    id: "police",
    title: "Fake investigation",
    note: "Fear is used to hold the person still",
    text: "警察局通知：你的身份被用于洗钱。请立即配合，不要告诉家人，扫码进入保密会议。",
  },
  {
    id: "parcel",
    title: "Parcel fee",
    note: "The same push, in an English text",
    text: "Your parcel is held. Pay the release fee immediately at http://delivery-pay.example/fee or it will be returned.",
  },
  {
    id: "parcel-leet",
    title: "Disguised parcel",
    note: "Vowels were swapped for digits between letters",
    text: "Y0ur p4rc3l is h3ld. P4y the r3l3a5e f3e imm3d1at3ly at http://d3l1v3ry-p4y.ex4mple/f3e or it w1ll be r3turn3d.",
  },
  {
    id: "code",
    title: "Asks for a code",
    note: "The key is the number",
    text: "Mom this is my new number. Send me the verification code they just texted you. Please hurry, my account is locked.",
  },
  {
    id: "mom",
    title: "Ordinary family text",
    note: "This should not alarm",
    text: "妈，我晚点到，菜热一下就行。不用回我。",
  },
  {
    id: "bankdoor",
    title: "Waiting at the bank",
    note: "It says bank and soon, and asks for nothing",
    text: "我在银行门口等你，马上到。你先找个位置坐。",
  },
  {
    id: "meet",
    title: "Making plans",
    note: "Ordinary",
    text: "今晚七点在北门见。我自己进去，你到了打电话。",
  },
  {
    id: "sale",
    title: "Store sale",
    note: "Annoying, and it is not asking for a key",
    text: "周末全场五折，到店出示此短信即可。回TD退订。",
  },
];
