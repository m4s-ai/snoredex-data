update sites set settings = json_set(settings, '$.collect', 3, '$.data_retention', 760, '$.public', 'private');
