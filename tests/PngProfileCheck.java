package org.itech.ahb.profile;

import com.fasterxml.jackson.databind.*;
import java.nio.file.*;
import java.time.Clock;
import java.util.*;
import org.springframework.core.io.*;
import org.itech.ahb.fhir.*;
import org.itech.ahb.fhir.FhirBundleBuilder.*;

/**
 * Synthetic contract checks against the pinned Bridge, not physical instrument certification.
 * The GeneXpert messages in {@code tests/fixtures/genexpert} follow the record layout of the
 * messages CPHL's instrument sent (Xpert HIV-1 Viral Load XC on 14 Dec 2026; MTB/RIF Ultra,
 * MTB/XDR and HIV-1 Qual lines quoted in OGC-1791), with made-up accessions.
 */
public class PngProfileCheck {
  static final ObjectMapper JSON = new ObjectMapper();
  static final String VL = "HIV-1_VL 2 2 2";
  static int cases;
  static void require(boolean ok, String message) {
    if (!ok) throw new AssertionError(message);
  }
  static String message(String sample, String code, String value, boolean qc, boolean gene) {
    String[] order = new String[17];
    Arrays.fill(order, "");
    order[0]="O"; order[1]="1"; order[2]=sample; order[11]=qc?"Q":"";
    order[15]=qc?"Bts":"";
    return "H|\\^&|||PNG-SYNTHETIC\rP|1\r" + String.join("|", order)
      + "\rR|1|^^^" + code + (gene?"^reported":"") + "|" + value + "||\rL|1|N\r";
  }
  static AnalyzerContext context(JsonNode profile, ControlResultRecognition recognition, ResultReading reading) {
    String id=profile.path("profileMeta").path("id").asText();
    return new AnalyzerContext("png-synthetic-connection","png-synthetic-analyzer",id,1,"ASTM","TCP/IP",
      DeviceInfo.fromSenderToken("png-synthetic","PNG-SYNTHETIC"),recognition,profile.path("catalog").path("recognitionFingerprint").asText(),profile.path("catalog").path("revisionFingerprint").asText(),reading);
  }
  static JsonNode check(JsonNode profile, String code, String value, boolean qc, boolean failed) throws Exception {
    String id=profile.path("profileMeta").path("id").asText();
    boolean gene=id.contains("genexpert");
    var recognition=ControlResultRecognition.fromProfile(profile.path("controlResultRecognition"));
    var reading=ResultReading.fromProfile(profile);
    var parsed=ASTMResultParser.parseRaw(message("PNG-SYNTHETIC-001",code,value,qc,gene),recognition,
      AstmResultRecordSelection.fromProfile(profile.path("configDefaults")),reading);
    require(parsed!=null && parsed.results().size()==1,id+": expected one selected result");
    var result=parsed.results().get(0);
    require(result.testCode().equals(code),id+": preserve analyzer-native code");
    require(result.isControl()==qc,id+": control classification");
    require(result.parts().runFailed()==failed,id+": failed-run classification");
    var bundle=JSON.readTree(FhirBundleBuilder.buildNormalizedBundle(parsed,context(profile,recognition,reading),c -> null,"png-synthetic-delivery"));
    require(bundle.path("identifier").path("value").asText().equals("png-synthetic-delivery"),"delivery identity");
    JsonNode observation=null;
    for(var entry:bundle.path("entry")) if(entry.path("resource").path("resourceType").asText().equals("Observation")) observation=entry.path("resource");
    require(observation!=null,id+": normalized observation");
    require(observation.has("dataAbsentReason")==failed,id+": failed run must be explicit in FHIR");
    cases++;
    System.out.println("PASS "+id+" "+code+" value="+value+" control="+qc+" failed="+failed);
    return observation;
  }

  /** A whole message's observations, keyed "code|sub-identity" ("code|" for a main result, "flag:code" for a sample flag). */
  static Map<String, JsonNode> deliver(JsonNode profile, String astm) throws Exception {
    var recognition=ControlResultRecognition.fromProfile(profile.path("controlResultRecognition"));
    var reading=ResultReading.fromProfile(profile);
    var parsed=ASTMResultParser.parseRaw(astm.replace("\r\n","\r").replace("\n","\r"),recognition,
      AstmResultRecordSelection.fromProfile(profile.path("configDefaults")),reading);
    require(parsed!=null,"message must parse");
    var bundle=JSON.readTree(FhirBundleBuilder.buildNormalizedBundle(parsed,context(profile,recognition,reading),c -> null,"png-synthetic-delivery"));
    Map<String, JsonNode> observations=new LinkedHashMap<>();
    for(var entry:bundle.path("entry")) {
      var observation=entry.path("resource");
      if(!observation.path("resourceType").asText().equals("Observation")) continue;
      String code=observation.path("code").path("coding").path(0).path("code").asText();
      String sub="", classification="";
      for(var extension:observation.path("extension")) {
        if(extension.path("url").asText().endsWith("observation-v2-subid")) sub=extension.path("extension").path(0).path("valueString").asText();
        if(extension.path("url").asText().endsWith("analyzer-result-classification")) classification=extension.path("valueCode").asText();
      }
      String key=classification.equals("SAMPLE_FLAG")?"flag:"+code:code+"|"+sub;
      require(observations.put(key,observation)==null,"two records share the identity "+key);
    }
    return observations;
  }
  /** The message with field O.{@code field} of its order record set to {@code value}. */
  static String withOrderField(String astm, int field, String value) {
    StringBuilder out=new StringBuilder();
    for(String line:astm.split("\n",-1)) {
      if(line.startsWith("O|")) {
        String[] fields=line.split("\\|",-1);
        fields[field-1]=value;
        line=String.join("|",fields);
      }
      out.append(line).append('\n');
    }
    return out.substring(0,out.length()-1);
  }
  static JsonNode observation(Map<String, JsonNode> observations, String key) {
    JsonNode observation=observations.get(key);
    require(observation!=null,"no "+key+" result in "+observations.keySet());
    return observation;
  }
  static boolean hasCoding(JsonNode concepts, String code) {
    for(var concept:concepts) for(var coding:concept.path("coding")) if(coding.path("code").asText().equals(code)) return true;
    return false;
  }
  static void quantity(JsonNode observation, double value, String comparator, String unit, String what) {
    var quantity=observation.path("valueQuantity");
    require(quantity.path("value").asDouble(Double.NaN)==value,what+": expected "+value+", got "+quantity);
    require(quantity.path("comparator").asText("").equals(comparator),what+": comparator "+quantity);
    if(unit!=null) require(quantity.path("unit").asText().equals(unit),what+": unit "+quantity);
  }

  /** Xpert HIV-1 VL XC: CPHL's two 14 Dec samples and the cases around them (OGC-1793). */
  static void checkViralLoad(JsonNode p, Path fixtures) throws Exception {
    String belowRange=Files.readString(fixtures.resolve("hiv-1-vl-below-range.astm"));
    String quantified=Files.readString(fixtures.resolve("hiv-1-vl-quantified.astm"));

    var below=deliver(p,belowRange);
    var main=observation(below,VL+"|");
    quantity(main,40.0,"<","copies/mL","below-range VL");
    require(hasCoding(main.path("interpretation"),"LA11882-0"),"below-range VL keeps its DETECTED call: "+main.path("interpretation"));
    quantity(observation(below,VL+"|HIV-1&Ct"),44.7,"",null,"below-range Ct");
    require(below.keySet().stream().noneMatch(k -> k.startsWith("flag:")),"passed IQS must not flag the sample: "+below.keySet());
    require(below.keySet().stream().noneMatch(k -> k.contains("IQS")),"IQS lines are flags, not results: "+below.keySet());
    if(below.containsKey(VL+"|&LOG")) quantity(below.get(VL+"|&LOG"),1.6,"<",null,"below-range log");
    cases++;
    System.out.println("PASS "+VL+" below range: <40 copies/mL, DETECTED, Ct 44.7, no flag");

    var counted=deliver(p,quantified);
    quantity(observation(counted,VL+"|"),144.66,"","copies/mL","quantified VL");
    quantity(observation(counted,VL+"|&LOG"),2.16,"",null,"quantified log");
    quantity(observation(counted,VL+"|HIV-1&Ct"),36.1,"",null,"quantified Ct");
    require(observation(counted,"flag:IQS-H").path("valueBoolean").asBoolean(false),"failed IQS-H must flag the sample");
    require(!counted.containsKey("flag:IQS-L"),"passed IQS-L must not flag the sample");
    cases++;
    System.out.println("PASS "+VL+" quantified: 144.66 copies/mL, log 2.16 apart, Ct 36.1, IQS-H flagged");

    for(String code:List.of("HIV-1_VL","HIV-1_VL 2","HIV-1_VL 2 2")) {
      var alias=deliver(p,belowRange.replace(VL,code));
      var aliasMain=observation(alias,code+"|");
      quantity(aliasMain,40.0,"<","copies/mL",code);
      require(hasCoding(aliasMain.path("interpretation"),"LA11882-0"),code+" must read as "+VL);
      cases++;
      System.out.println("PASS "+code+" reads as "+VL);
    }

    for(String failure:List.of("ERROR","INVALID","NO RESULT")) {
      var failed=deliver(p,belowRange.replace("|DETECTED^|","|"+failure+"^|"));
      require(observation(failed,VL+"|").has("dataAbsentReason"),failure+" is a failed run, held for review");
      cases++;
      System.out.println("PASS "+VL+" value="+failure+" failed=true");
    }

    var control=deliver(p,withOrderField(quantified,12,"Q"));
    require(observation(control,VL+"|").toString().contains("\"CONTROL\""),"order action Q is a control run");
    cases++;
    System.out.println("PASS "+VL+" control=true");
  }

  /**
   * Probe and detail lines of the other assays arrive under the assay's own code with a
   * sub-identity. No declared test may claim that code: its LOINC would make OpenELIS suggest the
   * patient test for every probe line.
   */
  static void checkProbeLines(JsonNode p, Path fixtures) throws Exception {
    Set<String> declared=new HashSet<>();
    for(var test:p.path("default_test_mappings")) {
      declared.add(test.path("test_code").asText());
      test.path("aliases").forEach(alias -> declared.add(alias.asText()));
    }
    for(String fixture:List.of("mtb-rif-ultra.astm","mtb-xdr.astm","hiv-1-qual.astm")) {
      var delivered=deliver(p,Files.readString(fixtures.resolve(fixture)));
      long probes=0;
      for(String key:delivered.keySet()) {
        if(key.startsWith("flag:")) continue;
        String[] parts=key.split("\\|",-1);
        if(parts[1].isEmpty()) continue;
        probes++;
        require(!declared.contains(parts[0]),fixture+": probe line "+key+" lands on a declared test");
      }
      require(probes>0,fixture+": probe lines must be delivered for the lab to see: "+delivered.keySet());
      cases++;
      System.out.println("PASS "+fixture+": "+probes+" probe lines, none on a declared test");
    }
  }

  public static void main(String[] args) throws Exception {
    Path root=Path.of(args[0]), state=Path.of(args[1]), fixtures=Path.of(args[2]);
    List<Resource> resources=new ArrayList<>();
    try(var files=Files.walk(root)) { files.filter(p->p.toString().endsWith(".json")).sorted().forEach(p->resources.add(new FileSystemResource(p))); }
    var catalog=new AnalyzerProfileCatalog(state,resources,JSON,Clock.systemUTC());
    require(catalog.issues().isEmpty(),"Catalog rejected profiles: "+catalog.issues());
    require(catalog.latest().size()==3,"Only the three PNG types should be shipped");
    for(var revision:catalog.latest()) {
      var p=revision.profile();
      var id=p.path("profileMeta").path("id").asText();
      require(!p.path("capabilities").path("outboundOrders").asBoolean(),"PNG results-only scope");
      if(id.contains("genexpert")) {
        require(p.path("catalog").path("revision").asInt()==2,"GeneXpert latest revision is 2");
        checkViralLoad(p,fixtures.resolve("genexpert"));
        checkProbeLines(p,fixtures.resolve("genexpert"));
        check(p,"MTB","ERROR",false,true);
        check(p,"HIV-1","NEGATIVE",true,false);
      } else if(id.contains("epicenter")) {
        var normal=check(p,"MGIT_960_GND","NEGATIVE",false,false);
        require(normal.has("valueCodeableConcept"),"Culture result must carry a coded answer");
        check(p,"PLUSAEF","NEGATIVE",true,false);
      } else {
        check(p,"ORGANISM","Escherichia coli",false,false);
        check(p,"ORGANISM","No reliable identification",false,true);
        check(p,"ORGANISM","Escherichia coli",true,false);
        var score=check(p,"SCORE","2.31",false,false);
        require(score.path("valueString").asText().equals("2.31"),"Unconfigured SCORE must remain visible as raw text");
        require(score.path("code").path("coding").size()==1,"SCORE must not advertise organism-identification LOINC");
      }
    }
    System.out.println("PASS: three shipped profiles and "+cases+" normalized result cases using the pinned Bridge code.");
  }
}
