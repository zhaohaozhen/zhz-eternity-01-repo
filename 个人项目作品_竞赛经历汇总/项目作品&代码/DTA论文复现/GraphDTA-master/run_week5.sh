#!/bin/bash
mkdir -p logs_week5

DATASETS=("davis" "kiba")
SEEDS=(42 123 456)

echo "=== 开始第 5 周双卡批量实验 ==="

for data in "${DATASETS[@]}"; do
    for seed in "${SEEDS[@]}"; do
        if [ $((seed % 2)) -eq 0 ]; then
            GPU_ID=0
        else
            GPU_ID=1
        fi
        
        echo "排队任务: 数据集=$data, 种子=$seed, 使用 GPU=$GPU_ID"
        
        CUDA_VISIBLE_DEVICES=$GPU_ID nohup python -u train_prompt_model_v2.py \
            --dataset $data \
            --seed $seed \
            --epochs 50 \
            > logs_week5/${data}_seed${seed}_gpu${GPU_ID}.log 2>&1 &
            
        sleep 60
    done
done

echo "=== 所有第 5 周任务已提交后台！ ==="
