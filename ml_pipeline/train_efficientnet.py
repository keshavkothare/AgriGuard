import os
import time
import json
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader
from torchvision import datasets, models, transforms
from torchvision.models import efficientnet_b2, EfficientNet_B2_Weights
import matplotlib.pyplot as plt
from sklearn.metrics import classification_report, confusion_matrix
import seaborn as sns
import numpy as np
from collections import OrderedDict

# Hyperparameters from PRD
IMG_SIZE = 224
BATCH_SIZE = 32
NUM_EPOCHS = 50
LEARNING_RATE = 3e-4
WEIGHT_DECAY = 1e-4
LABEL_SMOOTH = 0.10
DROPOUT = 0.30
SAVE_EVERY = 5
NUM_WORKERS = 2

# Directories
DATA_DIR = "./YourDatasetFolder"  # Expected to have train/ and val/
SAVE_DIR = "./saved_models"
os.makedirs(SAVE_DIR, exist_ok=True)

def get_data_loaders(data_dir, img_size, batch_size, num_workers):
    # Data Augmentation from PRD
    train_transforms = transforms.Compose([
        transforms.Resize((img_size + 32, img_size + 32)),
        transforms.RandomCrop(img_size),
        transforms.RandomHorizontalFlip(p=0.50),
        transforms.RandomVerticalFlip(p=0.20),
        transforms.RandomRotation(degrees=25),
        transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.25, hue=0.06),
        transforms.RandomPerspective(distortion_scale=0.2, p=0.30),
        transforms.RandomGrayscale(p=0.05),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        transforms.RandomErasing(p=0.15, scale=(0.02, 0.12))
    ])

    val_transforms = transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    train_dir = os.path.join(data_dir, 'train')
    val_dir = os.path.join(data_dir, 'val')

    if not os.path.exists(train_dir) or not os.path.exists(val_dir):
        print(f"Dataset folders {train_dir} or {val_dir} not found. Please ensure they exist before training.")
        return None, None, []

    train_dataset = datasets.ImageFolder(train_dir, transform=train_transforms)
    val_dataset = datasets.ImageFolder(val_dir, transform=val_transforms)

    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True, num_workers=num_workers, pin_memory=True)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False, num_workers=num_workers, pin_memory=True)

    class_names = train_dataset.classes

    # Save class map
    class_map = {i: name for i, name in enumerate(class_names)}
    with open(os.path.join(SAVE_DIR, 'class_map.json'), 'w') as f:
        json.dump(class_map, f, indent=4)

    return train_loader, val_loader, class_names

def create_model(num_classes, dropout_rate):
    # Load pretrained EfficientNetB2
    weights = EfficientNet_B2_Weights.DEFAULT
    model = efficientnet_b2(weights=weights)
    
    # Replace classifier head
    in_features = model.classifier[1].in_features
    model.classifier = nn.Sequential(
        nn.Dropout(p=dropout_rate, inplace=True),
        nn.Linear(in_features, num_classes)
    )
    return model

def save_checkpoint(epoch, model, optimizer, scheduler, history, val_acc, class_names, is_best=False, is_final=False):
    checkpoint = {
        'epoch': epoch,
        'backbone': 'efficientnet_b2',
        'num_classes': len(class_names),
        'img_size': IMG_SIZE,
        'class_names': class_names,
        'model_state': model.state_dict(),
        'optim_state': optimizer.state_dict() if not is_final else None,
        'sched_state': scheduler.state_dict() if not is_final else None,
        'history': history,
        'val_acc': val_acc
    }
    
    if is_best:
        torch.save(checkpoint, os.path.join(SAVE_DIR, 'best_model.pt'))
        print(f"Saved new best model with Val Acc: {val_acc:.4f}")
    elif is_final:
        # Clean final package
        clean_checkpoint = {k: v for k, v in checkpoint.items() if k not in ['optim_state', 'sched_state']}
        torch.save(clean_checkpoint, os.path.join(SAVE_DIR, 'final_model.pt'))
        print(f"Saved final clean model.")
    else:
        torch.save(checkpoint, os.path.join(SAVE_DIR, f'checkpoint_epoch_{epoch:03d}.pt'))
        print(f"Saved checkpoint at epoch {epoch}")

def plot_curves(history):
    epochs = range(1, len(history['train_loss']) + 1)
    
    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(18, 5))
    
    # Loss
    ax1.plot(epochs, history['train_loss'], 'b-', label='Train Loss')
    ax1.plot(epochs, history['val_loss'], 'r-', label='Val Loss')
    ax1.set_title('Training and Validation Loss')
    ax1.set_xlabel('Epochs')
    ax1.set_ylabel('Loss')
    ax1.legend()
    
    # Accuracy
    ax2.plot(epochs, history['train_acc'], 'b-', label='Train Acc')
    ax2.plot(epochs, history['val_acc'], 'r-', label='Val Acc')
    ax2.set_title('Training and Validation Accuracy')
    ax2.set_xlabel('Epochs')
    ax2.set_ylabel('Accuracy')
    ax2.legend()
    
    # Learning Rate
    ax3.plot(epochs, history['lr'], 'g-', label='Learning Rate')
    ax3.set_title('Learning Rate Schedule')
    ax3.set_xlabel('Epochs')
    ax3.set_ylabel('LR')
    ax3.legend()
    
    plt.tight_layout()
    plt.savefig(os.path.join(SAVE_DIR, 'training_curves.png'), dpi=150)
    plt.close()

def evaluate_model(model, dataloader, device, class_names):
    model.eval()
    all_preds = []
    all_labels = []
    
    with torch.no_grad():
        for inputs, labels in dataloader:
            inputs = inputs.to(device)
            labels = labels.to(device)
            
            outputs = model(inputs)
            _, preds = torch.max(outputs, 1)
            
            all_preds.extend(preds.cpu().numpy())
            all_labels.extend(labels.cpu().numpy())
            
    # Confusion Matrix
    cm = confusion_matrix(all_labels, all_preds)
    plt.figure(figsize=(20, 20))
    sns.heatmap(cm, annot=False, cmap='Blues', xticklabels=class_names, yticklabels=class_names)
    plt.title('Confusion Matrix')
    plt.ylabel('True Label')
    plt.xlabel('Predicted Label')
    plt.savefig(os.path.join(SAVE_DIR, 'confusion_matrix.png'), dpi=150)
    plt.close()
    
    # Classification Report
    report = classification_report(all_labels, all_preds, target_names=class_names, zero_division=0)
    with open(os.path.join(SAVE_DIR, 'classification_report.txt'), 'w') as f:
        f.write(report)
        
    print("\nClassification Report generated.")

def train_model():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Training on device: {device}")
    
    train_loader, val_loader, class_names = get_data_loaders(DATA_DIR, IMG_SIZE, BATCH_SIZE, NUM_WORKERS)
    if not train_loader:
        return
        
    num_classes = len(class_names)
    print(f"Found {num_classes} classes.")
    
    model = create_model(num_classes, DROPOUT)
    model = model.to(device)
    
    criterion = nn.CrossEntropyLoss(label_smoothing=LABEL_SMOOTH)
    optimizer = optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=WEIGHT_DECAY, betas=(0.9, 0.999))
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=NUM_EPOCHS, eta_min=1e-6)
    
    history = {'train_loss': [], 'train_acc': [], 'val_loss': [], 'val_acc': [], 'lr': []}
    best_val_acc = 0.0
    
    start_time = time.time()
    
    for epoch in range(1, NUM_EPOCHS + 1):
        print(f"\nEpoch {epoch}/{NUM_EPOCHS}")
        print("-" * 10)
        
        # Train Phase
        model.train()
        running_loss = 0.0
        running_corrects = 0
        
        for inputs, labels in train_loader:
            inputs = inputs.to(device)
            labels = labels.to(device)
            
            optimizer.zero_grad()
            
            with torch.set_grad_enabled(True):
                outputs = model(inputs)
                _, preds = torch.max(outputs, 1)
                loss = criterion(outputs, labels)
                
                loss.backward()
                nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                optimizer.step()
                
            running_loss += loss.item() * inputs.size(0)
            running_corrects += torch.sum(preds == labels.data)
            
        epoch_loss = running_loss / len(train_loader.dataset)
        epoch_acc = running_corrects.double() / len(train_loader.dataset)
        
        # Val Phase
        model.eval()
        val_running_loss = 0.0
        val_running_corrects = 0
        
        with torch.no_grad():
            for inputs, labels in val_loader:
                inputs = inputs.to(device)
                labels = labels.to(device)
                
                outputs = model(inputs)
                _, preds = torch.max(outputs, 1)
                loss = criterion(outputs, labels)
                
                val_running_loss += loss.item() * inputs.size(0)
                val_running_corrects += torch.sum(preds == labels.data)
                
        val_epoch_loss = val_running_loss / len(val_loader.dataset)
        val_epoch_acc = val_running_corrects.double() / len(val_loader.dataset)
        
        current_lr = optimizer.param_groups[0]['lr']
        scheduler.step()
        
        print(f"Train Loss: {epoch_loss:.4f} Acc: {epoch_acc:.4f}")
        print(f"Val Loss: {val_epoch_loss:.4f} Acc: {val_epoch_acc:.4f}")
        print(f"LR: {current_lr:.6f}")
        
        history['train_loss'].append(epoch_loss)
        history['train_acc'].append(epoch_acc.item())
        history['val_loss'].append(val_epoch_loss)
        history['val_acc'].append(val_epoch_acc.item())
        history['lr'].append(current_lr)
        
        # Save checkpoints
        if val_epoch_acc > best_val_acc:
            best_val_acc = val_epoch_acc
            save_checkpoint(epoch, model, optimizer, scheduler, history, val_epoch_acc.item(), class_names, is_best=True)
            
        if epoch % SAVE_EVERY == 0:
            save_checkpoint(epoch, model, optimizer, scheduler, history, val_epoch_acc.item(), class_names, is_best=False)

    time_elapsed = time.time() - start_time
    print(f"\nTraining complete in {time_elapsed // 60:.0f}m {time_elapsed % 60:.0f}s")
    print(f"Best Val Acc: {best_val_acc:.4f}")
    
    # Save final model and artifacts
    save_checkpoint(NUM_EPOCHS, model, optimizer, scheduler, history, val_epoch_acc.item(), class_names, is_final=True)
    with open(os.path.join(SAVE_DIR, 'training_history.json'), 'w') as f:
        json.dump(history, f)
    plot_curves(history)
    
    # Load best model for evaluation
    best_model_path = os.path.join(SAVE_DIR, 'best_model.pt')
    if os.path.exists(best_model_path):
        checkpoint = torch.load(best_model_path, map_location=device)
        model.load_state_dict(checkpoint['model_state'])
        evaluate_model(model, val_loader, device, class_names)

if __name__ == '__main__':
    train_model()
