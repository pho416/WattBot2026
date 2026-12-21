import copy
import json
from pathlib import Path
import pytest
from wattbot.visual.gave.structural import attach, check_binding, structure, rank_figures, scale_coordinates, structural_crop_box, crop_records, entity_panel_crop_box, compact_ocr, subplot_associations, subplot_crop_box
from wattbot.visual.gave.binding import independent_dual_axis_measure, independent_line_value_at_x, independent_scatter_min_at_x, independent_stacked_bar_argmax, independent_stacked_bar_measure, reconcile_visual_claims

def test_structural_checks_do_not_claim_semantic_verification():
    s=structure([{'kind':'plot','bbox':[0,0,20,20]}],[{'text':'Model A','bbox':[1,2,3,4]}])
    result=check_binding({'plot_id':'det_1','legend_label_id':'text_1','entity':'Model B','axis_id':'missing'},s)
    assert result['semantic_axis_binding']=='unverified'
    assert {x['result'] for x in result['checks']} == {'pass','fail','conflict'}

def test_attach_preserves_request_and_rejects_answers():
    body={'model':'model','messages':[{'role':'system','content':'contract'},{'role':'user','content':'question and context'}]}
    original=copy.deepcopy(body); source={'document_id':'paper1','page':3,'figure':'Fig. 2','image_sha256':'a'*64,'method':'test'}
    changed=attach(body,source,{'observations':[]},{'semantic_axis_binding':'unverified'})
    assert body==original and changed['messages'][0]==body['messages'][0]
    assert changed['messages'][1]['content'].startswith(body['messages'][1]['content'])
    with pytest.raises(ValueError): attach(body,source,{'answer':2},{})
    with pytest.raises(ValueError): rank_figures('question',[{'document_id':'../unsafe','page':1}],'.')

def test_structural_boxes_follow_resized_qwen_image_frame():
    source={'plot':{'bbox':[100,50,900,450]},'nested':[{'region':[0,0,1000,500]}]}
    scaled=scale_coordinates(source,(1000,500),(500,250))
    assert scaled['plot']['bbox']==[50,25,450,225]
    assert scaled['nested'][0]['region']==[0,0,500,250]
    assert scaled['coordinate_reference']['source_size']==[1000,500]
    assert source['plot']['bbox']==[100,50,900,450]

def test_dual_axis_binding_uses_metric_title_color_and_tick_calibration():
    root=Path(__file__).parents[1]
    base=root/'outputs/research/stage14_raster_visual_understanding/structural_first_20261126'
    image=root/'outputs/research/stage13_table_raster_research/stage13_20261124/figures/benchmark/P06_wu2021b_p2_x85.png'
    sha='1ad5fe316b0c23849e2a54649def380f73ec8c65480bb6360af7c4b380855721'
    ocr=json.loads((base/'ocr'/f'{sha}_rectified_v2.json').read_text())
    detections=json.loads((base/'chartdete'/f'{sha}.json').read_text())['detections']
    audit=json.loads((base/'d14_fullres_bound.json').read_text())['structure']
    result=independent_dual_axis_measure(image,"What was Facebook's PUE in 2016?",ocr,detections,audit)
    assert result['status']=='bound'
    assert result['axis_side']=='left'
    assert result['series']=='Facebook' and result['year']=='2016'
    assert 1.05 <= result['value'] <= 1.15
    assert result['tick_rmse'] < .01

def test_chart_crop_uses_axes_and_legend_not_page_margins():
    detections=[{'kind':'x_axis_area','bbox':[134,431,582,552]},
                {'kind':'legend_area','bbox':[214,329,498,341]},
                {'kind':'other','bbox':[0,0,694,300]}]
    box=structural_crop_box(detections,(694,587))
    assert box is not None and box[0]>0 and box[1]>0 and box[2]<694 and box[3]<587
    rows=[{'text':'chart','bbox':[200,440,300,451]}, {'text':'paragraph','bbox':[0,40,100,80]}]
    kept=crop_records(rows,box)
    assert [x['text'] for x in kept]==['chart']
    assert kept[0]['bbox'][0]==84

def test_entity_panel_crop_uses_local_query_entity_and_recovers_missed_axis_extent():
    detections=[{'kind':'xlabel','bbox':[228,439,313,451]},
                {'kind':'xlabel','bbox':[321,439,398,452]},
                {'kind':'xlabel','bbox':[410,439,484,452]},
                {'kind':'xlabel','bbox':[498,439,587,451]},
                {'kind':'xlabel','bbox':[142,547,220,559]},
                {'kind':'xlabel','bbox':[228,547,313,559]},
                {'kind':'xlabel','bbox':[321,547,401,560]},
                {'kind':'xlabel','bbox':[410,547,493,560]},
                {'kind':'xlabel','bbox':[492,547,586,560]},
                {'kind':'legend_area','bbox':[214,329,498,341]}]
    ocr=[{'text':'Mixtral','bbox':[143,346,191,366],'score':.99},
         {'text':'4','bbox':[130,400,138,410],'score':.95},
         {'text':'Mamba','bbox':[146,459,191,474],'score':.99}]
    box=entity_panel_crop_box(detections,ocr,'total execution time of sparse Mixtral, batch size 1',(694,587))
    assert box and box[1]<330 and box[3]<500 and box[0]<140
    rows=compact_ocr(ocr,'total execution time of sparse Mixtral batch size 1')
    assert len(rows)==2 and any(x['t']=='Mixtral' for x in rows)

def test_stacked_total_correction_and_neighboring_category_control():
    import hashlib
    from wattbot.visual.gave.structural import entity_panel_crop_box
    root=Path(__file__).parents[1]
    base=root/'outputs/research/stage14_raster_visual_understanding/structural_first_20261126'
    image=base/'auto_q565_selected.png'; digest=hashlib.sha256(image.read_bytes()).hexdigest()
    elements=json.loads((base/'chartdete'/f'{digest}.json').read_text())['detections']
    bars=json.loads((base/'chartdete_bar'/f'{digest}.json').read_text())['detections']
    ocr=json.loads((base/'ocr'/f'{digest}.json').read_text())
    observations=[]
    for row in ocr['observations']:
        p=row['polygon']; observations.append({'text':row['text'],'bbox':[min(x[0] for x in p),min(x[1] for x in p),max(x[0] for x in p),max(x[1] for x in p)],'score':row['score']})
    crop=entity_panel_crop_box(elements,observations,'total execution time sparse Mixtral batch size 1',(694,587))
    question='What is the total execution time, in seconds, of a sparse Mixtral model with a batch size of 1 fine-tuned with a NVIDIA A40-48 GB GPU?'
    measurement=independent_stacked_bar_measure(str(image),question,ocr,elements,bars,crop)
    assert measurement['status']=='bound' and measurement['category']=='sparse(bsz=1)'
    assert 2.7 < measurement['value'] < 3.0
    assert measurement['component_series_present']==['Forward','Backward']
    assert measurement['component_series_absent']==['Optimizer']
    raw=json.loads((base/'auto_q565_qwen_panel_gpu14.json').read_text())['evidence_json']
    fixed=reconcile_visual_claims(raw,measurement)
    assert fixed['observations'][-1]['scope']=='total'
    assert 2.7 < fixed['observations'][-1]['value'] < 3.0
    assert fixed['conflicts'] and fixed['conflicts'][0]['model_observation']['series']=='Optimizer'
    assert not any('total height' in r.lower() and '2.0' in r for r in fixed['relations'])
    control='What was the total execution time of sparse Mixtral batch size 10?'
    control_crop=entity_panel_crop_box(elements,observations,control,(694,587))
    control_measure=independent_stacked_bar_measure(str(image),control,ocr,elements,bars,control_crop)
    assert control_measure['status']=='bound' and control_measure['category']=='sparse(bsz=10)'
    assert 3.7 < control_measure['value'] < 4.2
    comparison='Which sparse Mixtral batch size gives the largest total execution time?'
    comparison_crop=entity_panel_crop_box(elements,observations,comparison,(694,587))
    ranked=independent_stacked_bar_argmax(str(image),comparison,ocr,elements,bars,comparison_crop)
    assert ranked['status']=='bound' and ranked['selected_category']=='sparse(bsz=32)'
    assert ranked['measurements'][0]['value']<ranked['measurements'][1]['value']<ranked['measurements'][2]['value']
    reconciled_rank=reconcile_visual_claims({'observations':[]},ranked)
    assert reconciled_rank['observations'][-1]['selected_batch_size']==32

def test_side_by_side_subplots_keep_each_plot_and_its_subcaption():
    root=Path(__file__).parents[1]
    base=root/'outputs/research/stage14_raster_visual_understanding/structural_first_20261126'
    digest='4367560c22d96b9387b0b2d11fb9a1f64610e96198c1a9bf36bf1a2ad16d4dea'
    detections=json.loads((base/'chartdete'/f'{digest}.json').read_text())['detections']
    raw=json.loads((base/'ocr'/f'{digest}.json').read_text())['observations']; observations=[]
    for row in raw:
        p=row['polygon']; observations.append({'text':row['text'],'bbox':[min(x[0] for x in p),min(x[1] for x in p),max(x[0] for x in p),max(x[1] for x in p)],'score':row['score']})
    panels=subplot_associations(detections,observations,(1329,612))
    assert len(panels)==2
    captions=[' '.join(x['text'] for x in p['subcaptions']) for p in panels]
    assert any('Dense 201' in x for x in captions)
    assert any('6B parameters Transformer' in x for x in captions)
    crop=subplot_crop_box(detections,panels,(1329,612))
    assert crop and crop[1]<149 and crop[3]>=565 and crop[0]>0 and crop[2]<1329
    receipt=json.loads((base/'h08_subplot_qwen_gpu14.json').read_text())
    assert receipt['status']=='ok' and receipt['eos'] and receipt['input_tokens']<2600
    assert len(receipt['structure']['subplot_associations'])==2
    evidence=receipt['evidence_json']
    assert len(evidence['observations'])==2
    assert any('subplot (a)' in r and '80%' in r for r in evidence['relations'])
    assert any('subplot (b)' in r and '1.4%' in r for r in evidence['relations'])

def test_automatic_figure_evidence_is_in_exact_native_request():
    from wattbot.evidence.c2_requests import request_bytes
    root=Path(__file__).parents[1]
    base=root/'outputs/research/stage14_raster_visual_understanding/structural_first_20261126'
    artifact=json.loads((base/'auto_q565_native_gave.json').read_text())
    before=json.loads((base/'auto_q565_baseline_body.json').read_text())
    body=artifact['body']; after=copy.deepcopy(body); after['messages'][1]['content']=before['messages'][1]['content']
    assert after==before and artifact['all_non_user_fields_unchanged']
    assert artifact['dispatch_performed'] is False
    assert artifact['selected_figure']['document_id']=='xia2024' and artifact['selected_figure']['figure']=='Fig. 4'
    assert artifact['selected_figure']['source_sha256']
    assert request_bytes(body)==artifact['serialized_request_bytes']<256000
    assert '[ref_id=xia2024; source_type=raster_figure;' in body['messages'][1]['content']
    assert 'independent_stacked_bar_measurement' in body['messages'][1]['content']

def test_stacked_component_share_uses_pixels_when_dual_axes_are_present():
    from wattbot.visual.gave.binding import independent_stacked_bar_measure
    root=Path(__file__).parents[1]
    base=root/'outputs/research/stage14_raster_visual_understanding/structural_first_20261126'
    digest='42b90643eb13df920e08b7fa73aca9f32d0c814fe216711daf0bb44ae13de006'
    image=root/'outputs/research/stage14_raster_visual_understanding/evidence_reasoning_20261126/experiments/new_holdout_candidate_search/C008_glc2025_p34_x243.png'
    assert __import__('hashlib').sha256(image.read_bytes()).hexdigest()==digest
    elements=json.loads((base/'chartdete'/f'{digest}.json').read_text())['detections']
    bars=json.loads((base/'chartdete_bar'/f'{digest}.json').read_text())['detections']
    ocr=json.loads((base/'ocr'/f'{digest}.json').read_text())
    question='In the 2023 stacked column, which category contributes the largest segment? Give the category and its approximate share of the total column.'
    crop=structural_crop_box(elements,(2145,1555))
    result=independent_stacked_bar_measure(str(image),question,ocr,elements,bars,crop)
    assert result['status']=='bound' and result['category']=='2023'
    assert result['largest_component']=='Public Water Supply'
    assert .72<result['largest_share']<.88
    assert len(result['components'])>=3
    reconciled=reconcile_visual_claims({'observations':[]},result)
    assert reconciled['observations'][-1]['scope']=='component_share'
    assert reconciled['observations'][-1]['series']=='Public Water Supply'

def test_scatter_legend_binding_handles_jitter_and_duplicate_detector_patches():
    import hashlib
    root=Path(__file__).parents[1]
    base=root/'outputs/research/stage14_raster_visual_understanding/structural_first_20261126'
    digest='caa209a4dfcfe535053042ce8e464f93a04b9f07928bf116aea4ffe21ffae108'
    image=root/'outputs/research/stage14_raster_visual_understanding/evidence_reasoning_20261126/experiments/new_holdout_candidate_search/C035_luccioni2023_p19_x443.png'
    assert hashlib.sha256(image.read_bytes()).hexdigest()==digest
    elements=json.loads((base/'chartdete'/f'{digest}.json').read_text())['detections']
    ocr=json.loads((base/'ocr'/f'{digest}.json').read_text())
    question='Which company had the lowest carbon intensity in 2019?'
    result=independent_scatter_min_at_x(str(image),question,ocr,elements)
    assert result['status']=='bound' and result['measurement_type']=='scatter_min_at_x'
    assert result['lowest_series']=='Hydro' and 90<result['lowest_value']<130
    assert len(result['observations'])==5
    assert len({r['series'] for r in result['observations']})==5
    reconciled=reconcile_visual_claims({'observations':[{'series':'Oil','x':'2019','value':220}]},result)
    assert any('Hydro' in r and '2019' in r for r in reconciled['relations'])
    control=independent_scatter_min_at_x(str(image),'Which company had the lowest carbon intensity in 2018?',ocr,elements)
    assert control['status']=='bound' and control['year']=='2018'

def test_numeric_line_measurement_binds_scaled_x_and_axis_pixels():
    import hashlib
    root=Path(__file__).parents[1]
    base=root/'outputs/research/stage14_raster_visual_understanding/structural_first_20261126'
    digest='be0a911cb607acf6443130a6040b3439b81871a1dc11d48b9328bdaf49906943'
    image=root/'outputs/research/stage13_table_raster_research/stage13_20261124/figures/benchmark/P04_pronk2025_p4_x40.png'
    assert hashlib.sha256(image.read_bytes()).hexdigest()==digest
    detections=json.loads((base/'chartdete'/f'{digest}.json').read_text())['detections']
    ocr=json.loads((base/'ocr'/f'{digest}.json').read_text())
    result=independent_line_value_at_x(str(image),'What is the GPU consumption per request, in joules, for the 0.41-billion-parameter model?',ocr,detections)
    assert result['status']=='bound' and result['measurement_type']=='line_value_at_scaled_x'
    assert result['series']=='100' and abs(result['x_value']-.41)<1e-9
    assert 18<result['value']<23 and result['y_tick_rmse']<.5
    reconciled=reconcile_visual_claims({'observations':[{'series':'100','x':.41,'value':8}]},result)
    assert reconciled['observations'][-1]['source']=='independent_pixel_line_measurement'
    assert reconciled['conflicts'][0]['model_observation']['value']==8
    control=independent_line_value_at_x(str(image),'What is the GPU consumption per request, in joules, for the 0.5-billion-parameter model?',ocr,detections)
    assert control['status']=='bound' and 19<control['value']<25
